"""The interactive input loop (ARCHITECTURE.md §12)."""

import sys
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.completion import Completer
from prompt_toolkit.history import FileHistory, History, InMemoryHistory
from prompt_toolkit.input import Input
from prompt_toolkit.output import Output

from xoxo.config import config
from xoxo.runtime import Session
from xoxo.runtime.convert import exit_status
from xoxo.runtime.types import Result
from xoxo.shell.completer import LazyCompleter, session_completer
from xoxo.shell.execute import run_source
from xoxo.shell.keys import make_bindings
from xoxo.shell.prompt import prompt_text
from xoxo.syntax import SourceFile

_SIGINT_STATUS = 128 + 2


def make_history(path: Path) -> History:
    """prompt_toolkit's ``FileHistory`` at ``path`` (decision 5); if the file cannot be
    written, an ``InMemoryHistory`` and one line saying so."""
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("a"):  # ptk would only find out at the first save
            pass
    except OSError as error:
        reason = error.strerror or str(error)
        print(f"xoxo: history: {path}: {reason}; not saved", file=sys.stderr)
        return InMemoryHistory()
    return FileHistory(str(path))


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
        self.completer = completer or LazyCompleter(lambda: session_completer(session))
        self.prompt: PromptSession[str] = PromptSession(
            multiline=True,
            key_bindings=make_bindings(self.completer),
            completer=self.completer,
            complete_in_thread=True,
            complete_while_typing=False,
            history=make_history(config.history_path),
            auto_suggest=AutoSuggestFromHistory(),
            input=input,
            output=output,
        )
        self.count = 0

    def run(self) -> int:
        """Loop until ^D on an empty line or `exit`; return the exit status."""
        warned = False  # "There are stopped jobs." was said and nothing ran since
        while True:
            self._print_job_notices()
            try:
                text = self.prompt.prompt(
                    prompt_text(self.session), pre_run=self._warm_up
                )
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
            try:
                self._execute(text)
            except SystemExit as exit_:
                return exit_status(exit_)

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
        src = SourceFile(f"<xoxo-{self.count}>", text)
        try:
            run_source(self.session, src, interactive=True)
        except KeyboardInterrupt:  # ^C during a command: back to the prompt
            print("^C")
            self.session.last_result = Result(_SIGINT_STATUS, (_SIGINT_STATUS,))
