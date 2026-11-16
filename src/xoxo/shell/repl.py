"""The interactive input loop (ARCHITECTURE.md §12)."""

from prompt_toolkit import PromptSession
from prompt_toolkit.input import Input
from prompt_toolkit.output import Output

from xoxo.runtime import Session
from xoxo.runtime.types import Result
from xoxo.shell.execute import exit_code, run_source
from xoxo.shell.keys import make_bindings
from xoxo.shell.prompt import prompt_text
from xoxo.syntax import SourceFile

_SIGINT_STATUS = 128 + 2


class Repl:
    """Reads an input of one or more lines and runs it, as ``<xoxo-N>``."""

    def __init__(
        self,
        session: Session,
        *,
        input: Input | None = None,
        output: Output | None = None,
    ) -> None:
        self.session = session
        self.prompt: PromptSession[str] = PromptSession(
            multiline=True,
            key_bindings=make_bindings(),
            input=input,
            output=output,
        )
        self.count = 0

    def run(self) -> int:
        """Loop until ^D on an empty line or `exit`; return the exit status."""
        while True:
            try:
                text = self.prompt.prompt(prompt_text())
            except KeyboardInterrupt:  # ^C at the prompt clears the line
                continue
            except EOFError:  # ^D on an empty line
                return self.session.last_result.rc
            if not text.strip():
                continue
            try:
                self._execute(text)
            except SystemExit as exit_:
                return exit_code(exit_)

    def _execute(self, text: str) -> None:
        self.count += 1
        src = SourceFile(f"<xoxo-{self.count}>", text)
        try:
            run_source(self.session, src, interactive=True)
        except KeyboardInterrupt:  # ^C during a command: back to the prompt
            print("^C")
            self.session.last_result = Result(_SIGINT_STATUS, (_SIGINT_STATUS,))
