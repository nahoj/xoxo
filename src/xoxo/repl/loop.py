"""The interactive input loop."""

import builtins
import contextlib
import os
import sys
import termios
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from prompt_toolkit import PromptSession
from prompt_toolkit.application import run_in_terminal
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.completion import Completer
from prompt_toolkit.document import Document
from prompt_toolkit.history import FileHistory, History, InMemoryHistory
from prompt_toolkit.input import Input
from prompt_toolkit.key_binding import (
    KeyBindings,
    KeyBindingsBase,
    merge_key_bindings,
)
from prompt_toolkit.output import Output
from prompt_toolkit.shortcuts import CompleteStyle

from xoxo.config import config
from xoxo.interpreter.execute import run_source
from xoxo.repl import display
from xoxo.repl.completer import LazyCompleter, session_completer
from xoxo.repl.hooks import CommandHooks
from xoxo.repl.keys import MODIFY_OTHER_KEYS_OFF, MODIFY_OTHER_KEYS_ON, make_bindings
from xoxo.repl.lexer import XoxoLexer, make_style
from xoxo.repl.prompt import (
    PromptState,
    continuation,
    prompt_text,
    right_prompt_text,
)
from xoxo.runtime import Session
from xoxo.runtime.convert import exit_status, report_exit
from xoxo.runtime.types import Result
from xoxo.syntax import SourceFile, lone_value, split_margin
from xoxo.syntax.marks import modes_at
from xoxo.syntax.scan_cache import ScanCache
from xoxo.syntax.tokens import Mode

_SIGINT_STATUS = 128 + 2


def _warn_history(path: Path, error: OSError) -> None:
    reason = error.strerror or str(error)
    print(f"xoxo: history: {path}: {reason}; not saved", file=sys.stderr)


def is_private(text: str) -> bool:
    """An input that starts with a space or a tab is kept out of the history, as
    bash's ``HISTCONTROL=ignorespace`` does."""
    return text[:1].isspace()


class _EchoOff:
    """ECHO off on the terminal between two commands (decision 179): from the end of
    one command to the start of the next, through prompt_toolkit's raw mode and its
    exit, which restores the attributes it found at its entry. Otherwise the kernel
    would echo each Enter typed meanwhile. TCSANOW, never TCSAFLUSH, which drops
    typeahead. A no-op when stdin is not a terminal or the attributes cannot be read
    or set. ``off`` does nothing when already off (the attributes saved first are
    kept); ``restore`` is idempotent."""

    def __init__(self) -> None:
        self._saved: list[Any] | None = None

    def off(self) -> None:
        if self._saved is not None:
            return
        try:
            if sys.stdin.isatty():
                saved = termios.tcgetattr(0)
                changed = list(saved)
                changed[3] &= ~termios.ECHO
                termios.tcsetattr(0, termios.TCSANOW, changed)
                self._saved = saved
        except (termios.error, OSError, ValueError):
            self._saved = None

    def restore(self) -> None:
        saved, self._saved = self._saved, None
        if saved is not None:
            with contextlib.suppress(termios.error, OSError):
                termios.tcsetattr(0, termios.TCSANOW, saved)


class _PrivateAwareHistory(InMemoryHistory):
    """``InMemoryHistory`` without the private inputs."""

    def append_string(self, string: str) -> None:
        if not is_private(string):
            super().append_string(string)


class _TolerantFileHistory(FileHistory):
    """A ``FileHistory`` that survives losing its file during the session (the
    directory removed, the disk full): the first failed save says so, and the entries
    stay in ptk's memory list, which ``append_string`` fills before it stores."""

    def __init__(self, path: Path) -> None:
        super().__init__(str(path))
        self._path = path
        self._warned = False

    def append_string(self, string: str) -> None:
        if not is_private(string):
            super().append_string(string)

    def store_string(self, string: str) -> None:
        try:
            super().store_string(string)
        except OSError as error:
            if not self._warned:
                self._warned = True
                _warn_history(self._path, error)


def make_history(path: Path) -> History:
    """prompt_toolkit's ``FileHistory`` at ``path``; if the file cannot be
    written, an ``InMemoryHistory`` and one line saying so. A save that fails later
    says so once and the session goes on. Neither keeps a private input
    (``is_private``)."""
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("a"):  # ptk would only find out at the first save
            pass
    except OSError as error:
        _warn_history(path, error)
        return _PrivateAwareHistory()
    return _TolerantFileHistory(path)


def _is_terminal(output: Output) -> bool:
    """Whether ``output`` writes to a terminal (not ``xoxo -c``, a pipe, a test)."""
    try:
        return os.isatty(output.fileno())
    except (AttributeError, NotImplementedError, OSError, ValueError):
        return False


class Repl:
    """Reads an input of one or more lines and runs it, as ``<xoxo-N>``."""

    def __init__(
        self,
        session: Session,
        *,
        input: Input | None = None,
        output: Output | None = None,
        completer: Completer | None = None,
    ) -> None:
        self.session = session
        # One scan of the buffer serves highlighting and completion.
        self.cache = ScanCache()
        # The prompt's marks scan up to the cursor, highlighting the whole text: on
        # one cache each would undo the other's when the cursor is not at the end.
        self._marks_cache = ScanCache()
        # The last text and cursor, and their modes.
        self._last_modes: tuple[tuple[str, int], tuple[Mode, Mode]] | None = None
        # The command names that highlighting checks against; None until the
        # completion warm-up ends.
        self._known: frozenset[str] | None = None
        self.count = 0  # the inputs run
        self.completer = completer or LazyCompleter(
            lambda: session_completer(session, self._show_markers, self.cache),
            self._on_warm,
        )
        options = dict(config.prompt_toolkit)
        bindings: KeyBindingsBase = make_bindings(
            self.completer,
            readline_like=lambda: (
                self.prompt.complete_style == CompleteStyle.READLINE_LIKE
            ),
            autopair=lambda: config.autopair,
        )
        # What `on_ptk_create` handlers add (xonsh's atuin script binds ^R): after
        # xoxo's own, before the user's. `merge_key_bindings` follows later additions.
        event_bindings = KeyBindings()
        bindings = merge_key_bindings([bindings, event_bindings])
        extra_bindings = options.pop("key_bindings", None)
        if extra_bindings is not None:  # added to xoxo's, after them: they win
            bindings = merge_key_bindings([bindings, extra_bindings])
        history = make_history(config.history_path)
        self.prompt: PromptSession[str] = PromptSession(
            **{
                "multiline": True,
                "key_bindings": bindings,
                "completer": self.completer,
                "complete_in_thread": True,
                "complete_while_typing": False,
                "history": history,
                "auto_suggest": AutoSuggestFromHistory(),
                "enable_history_search": True,
                "lexer": XoxoLexer(  # plain when `config.highlight` is off
                    self.cache,
                    lambda: self._known,
                    self._variable,
                    lambda: self.count,
                ),
                "style": make_style(config.style),
                "prompt_continuation": continuation,
                **options,
                "input": input,
                "output": output,
            }
        )
        session.warn = self._above_the_prompt(session.warn)
        session.backend.fire_event(
            "on_ptk_create",
            prompter=self.prompt,
            history=history,
            completer=self.completer,
            bindings=event_bindings,
        )
        self._prefill = ""  # the next prompt's buffer
        self._echo = _EchoOff()
        self._prompt_state = PromptState()
        self._right_prompt_state = PromptState()
        self.hooks = CommandHooks(session)
        # Markers show in the bottom toolbar until the next keystroke.
        self.prompt.default_buffer.on_text_changed += self._clear_markers
        self.prompt.default_buffer.on_cursor_position_changed += self._clear_markers

    def _above_the_prompt(self, write: Callable[[str], None]) -> Callable[[str], None]:
        """``write``, called from another thread: while a line is being typed, what it
        writes goes above it, and the line is drawn again."""

        def warn(line: str) -> None:
            app = self.prompt.app
            loop, context = app.loop, app.context
            if app.is_running and loop is not None and context is not None:
                # RuntimeError: the line was accepted since, and its loop is closed
                with contextlib.suppress(RuntimeError):
                    loop.call_soon_threadsafe(
                        lambda: run_in_terminal(lambda: write(line)),
                        context=context.copy(),
                    )
                    return
            write(line)

        return warn

    def _variable(self, name: str) -> bool | None:
        """For highlighting: whether a variable ``name`` is set, or None when Python
        finds the name (the namespace, the builtins)."""
        namespace = self.session.namespace
        if (
            name in namespace
            or name in namespace["__builtins__"]
            or hasattr(builtins, name)  # one added since
        ):
            return None
        try:
            self.session.backend.env_value(name)
        except KeyError:
            return False
        return True

    def _modes(self) -> tuple[Mode, Mode]:
        """For the prompt's marks, which prompt_toolkit asks for many times per
        render: computed once per text and cursor."""
        document = self.prompt.default_buffer.document
        key = (document.text, document.cursor_position)
        if self._last_modes is None or self._last_modes[0] != key:
            self._last_modes = (key, modes_at(*key, self._marks_cache))
        return self._last_modes[1]

    def _on_warm(self) -> None:
        """The warm-up is done (in its thread): the command names are known now."""
        self._refresh_known()
        self.prompt.app.invalidate()

    def _refresh_known(self) -> None:
        """Take the command names again. The snapshot object stays when nothing
        changed, so that the lexer does not recolor for nothing."""
        names = frozenset(self.session.backend.command_names())
        if names != self._known:
            self._known = names

    def _show_markers(self, markers: tuple[str, ...], document: Document) -> None:
        """What a completion says besides its candidates (a failure, a refusal, a
        missing tool), from the completion thread: shown in the toolbar for as long as
        the buffer is as it was when asked."""
        buffer = self.prompt.default_buffer
        if not markers:
            self._clear_markers(buffer)
            return
        text = " | ".join(markers)

        def toolbar() -> str:
            return text if buffer.document == document else ""

        self.prompt.bottom_toolbar = toolbar
        self.prompt.app.invalidate()

    def _clear_markers(self, buffer: Buffer) -> None:
        if self.prompt.bottom_toolbar is not None:
            self.prompt.bottom_toolbar = None
            self.prompt.app.invalidate()

    def run(self) -> int:
        """Loop until ^D on an empty line or `exit`; return the exit status."""
        warned = False  # "There are stopped jobs." was said and nothing ran since
        previous_hook = sys.displayhook
        sys.displayhook = display.displayhook
        try:
            while True:
                self._echo.off()  # until the next command runs (decision 179)
                self._print_job_notices()
                self.session.backend.sync_pwd()
                try:
                    text = self._read()
                except KeyboardInterrupt:  # ^C at the prompt clears the line
                    continue
                except EOFError:  # ^D on an empty line
                    if not warned and self.session.backend.stopped_jobs():
                        print("There are stopped jobs.", file=sys.stderr)
                        warned = True  # a second ^D leaves, as in bash
                        continue
                    return self.session.last_result.returncode
                if not text.strip():
                    continue
                warned = False
                self._echo.restore()
                try:
                    self._execute(text)
                except SystemExit as exit_:
                    return report_exit(exit_)
        finally:
            sys.displayhook = previous_hook
            self._echo.restore()

    def _read(self) -> str:
        """One prompt. On a terminal, xterm's modifyOtherKeys (level 1) is on while it
        reads, so that Shift+Enter is told from Enter, and off again after, also on
        ^C, ^D and errors: commands run without it (as xonsh does)."""
        if self._known is not None:  # the warm-up is done: new aliases, a new $PATH
            self._refresh_known()
        message = prompt_text(self.session, self._prompt_state, self._modes)
        rprompt = (
            right_prompt_text(self.session, self._right_prompt_state, self._modes)
            if config.right_prompt != ""
            else None
        )
        output = self.prompt.output
        enabled = _is_terminal(output)
        if enabled:
            output.write_raw(MODIFY_OTHER_KEYS_ON)
            output.flush()
        try:
            extra: dict[str, Any] = {}
            if rprompt is not None:  # else `config.prompt_toolkit` may set it
                extra["rprompt"] = rprompt

            def pre_run() -> None:
                # Raw mode is entered with ECHO off and restores it off at its exit
                # (decision 179).
                self._warm_up()

            prefill, self._prefill = self._prefill, ""
            return self.prompt.prompt(
                message, pre_run=pre_run, default=prefill, **extra
            )
        finally:
            if enabled:
                output.write_raw(MODIFY_OTHER_KEYS_OFF)
                output.flush()

    def _print_job_notices(self) -> None:
        """Before a prompt: bash's line for each announced job that ended meanwhile."""
        for line in self.session.background.reap(self.session.backend):
            print(line, file=sys.stderr)

    def _warm_up(self) -> None:
        """Once the prompt is up, build the completion indexes in the background."""
        if isinstance(self.completer, LazyCompleter):
            self.completer.start()

    def _execute(self, text: str) -> None:
        self.count += 1
        # Leading indentation is the history opt-out, not a block: dropped here.
        body = split_margin(text)[1]
        lone = lone_value(body)
        if lone is not None:  # shown, as `@ $x` or `@ x`
            body = f"@ {lone.removeprefix('@')}"
        src = SourceFile(f"<xoxo-{self.count}>", body)
        input_text = text.removesuffix("\n")
        start = time.monotonic()
        status = 1
        self.hooks.before(input_text)
        started = time.time()
        try:
            status = run_source(self.session, src, interactive=True)
        except KeyboardInterrupt:  # ^C during a command: back to the prompt
            print("^C")
            self.session.last_result = Result(_SIGINT_STATUS, (_SIGINT_STATUS,))
            status = _SIGINT_STATUS
        except SystemExit as exit_:
            status = exit_status(exit_)
            raise
        finally:
            self.hooks.after(input_text, status, time.monotonic() - start, started)
        if lone is not None:
            self._prefill = self._command_prefill(lone)

    def _command_prefill(self, lone: str) -> str:
        """``$ $x`` or ``$ @(x)`` when the lone ``$x`` or ``@x`` just shown is a ``str``
        that names a command, so that Enter runs it; else nothing."""
        backend = self.session.backend
        try:
            if lone.startswith("$"):
                value = backend.env.get(lone[1:])
            else:
                value = self.session.namespace.get(lone[1:])
        except Exception:  # the value's own code can fail: nothing to offer then
            return ""
        if isinstance(value, str) and value in backend.command_names():
            # `$ @c` would run a command named "@c": the first word of a statement
            # stays literal (decorators), so the long form for `@name`.
            return f"$ {lone}" if lone[0] == "$" else f"$ @({lone[1:]})"
        return ""
