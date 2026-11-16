"""Diagnostics: what went wrong, where, and how it is shown (ARCHITECTURE.md §11)."""

from dataclasses import dataclass

from xoxo.syntax.source import SourceFile, Span


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """An error at a span of the source, with an optional hint."""

    span: Span
    message: str
    hint: str | None = None


class XoxoSyntaxError(Exception):
    """A diagnostic raised as an exception, carrying its source for rendering."""

    def __init__(self, diagnostic: Diagnostic, src: SourceFile) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic
        self.src = src

    def render(self) -> str:
        """The user-facing report: location, source line, carets, message, hint."""
        diagnostic = self.diagnostic
        lines = [
            *location_lines(self.src, diagnostic.span),
            f"xoxo: {diagnostic.message}",
        ]
        if diagnostic.hint:
            lines.append(f"hint: {diagnostic.hint}")
        return "\n".join(lines)


def location_lines(src: SourceFile, span: Span) -> list[str]:
    """Where ``span`` is: the file and line, the source line, carets under the span
    (to the end of the first line when it goes on). The one caret renderer, for syntax
    errors and for errors at run time."""
    line, col = src.line_col(span.start)
    text = src.line_text(line)
    end_line, end_col = src.line_col(span.end)
    end = end_col if end_line == line else len(text)
    # Keep tabs in the padding so the carets stay under the source line.
    padding = "".join(c if c == "\t" else " " for c in text[:col])
    carets = "^" * max(end - col, 1)
    return [
        f'  File "{src.name}", line {line}',
        f"    {text}",
        f"    {padding}{carets}",
    ]
