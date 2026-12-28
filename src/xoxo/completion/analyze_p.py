"""Contexts in Python text, read from the tokens.

Only what the text shows is used: a chain of plain names (`os.path`), the fixed types
of `$(…)`, `![…]`, `!(…)`, `$?` and of the left side of a value pipe that is a Unix
pipeline. The first parameter of a stage lambda is the value of its pipe.
A base that needs inference (a call, a subscript, a literal) is the shadow of its
expression (``completion.shadow``), for jedi; so is the input of a value-pipe stage
after Python stages (T8.6: the shadow of the chain up to the stage).
"""

import keyword
import re
from pathlib import Path
from typing import Literal, cast

from xoxo.completion.contexts import (
    Attr,
    Context,
    EnvVar,
    Expr,
    Module,
    Names,
    Nothing,
    Py,
    PyBase,
    PyStrPath,
    Typed,
)
from xoxo.completion.shadow import (
    NEEDS_INFERENCE,
    binding_stage,
    header_names,
    shadow_of,
    stage_pipe,
)
from xoxo.runtime.at_session import ATTRIBUTES as SESSION_ATTRIBUTES
from xoxo.runtime.at_session import AtSession, EnvView
from xoxo.runtime.types import Job, Result
from xoxo.syntax.arrows import arrows
from xoxo.syntax.source import Span
from xoxo.syntax.tokens import (
    PAREN_OPENERS,
    FrameKind,
    PStringFrame,
    ScanResult,
    Tok,
    Token,
)

_INFERENCE = NEEDS_INFERENCE
# Where a Python statement may start: in these frames, first or after these tokens.
_STATEMENT_FRAMES = frozenset({FrameKind.MODULE, FrameKind.BODY, FrameKind.P_REGION})
_BEFORE_STATEMENT = frozenset({Tok.INDENT, Tok.NEWLINE, Tok.SEMI, Tok.HEADER_COLON})
# The fixed type of each delimited form: what a value pipe or a `.` after it works on.
_FORM_TYPES: dict[Tok, Typed] = {
    Tok.SUBST_OPEN: Typed(str),
    Tok.CSUBST_OPEN: Typed(str),
    Tok.RESULT_OPEN: Typed(Result),
    Tok.UNCAPTURED_OPEN: Typed(Result),
    Tok.JOB_OPEN: Typed(Job),
}
_PIPES = frozenset({Tok.VPIPE, Tok.LPIPE, Tok.UPIPE})
# Tokens that, just before the cursor, leave no name to complete.
_FINISHED = frozenset(
    {
        Tok.PY_CLOSE, Tok.PY_STR, Tok.PATH_CLOSE, Tok.GLOB_CLOSE, Tok.CLOSE, Tok.VAR,
        Tok.STATUS,
    }
)  # fmt: skip


def python_context(
    text: str, cursor: int, result: ScanResult, tokens: list[Token]
) -> Context:
    """The context at a cursor in Python text; ``tokens`` are those of the statement
    at the cursor (the readers look no further back)."""
    top = result.stack[-1]
    if isinstance(top, PStringFrame):
        return _env_key(text, cursor, top, tokens) or _string(text, cursor, top)
    return _Reader(text, cursor, result, tokens).context()


def _string(text: str, cursor: int, frame: PStringFrame) -> Context:
    """Inside a string literal: a path (`open("/us|`)."""
    literal = frame.string
    quote = cast("Literal['\\'', '\"']", literal.quote[0])
    start = literal.body_start
    return PyStrPath(text[start:cursor], quote, Span(start, cursor), literal.path)


_ENV_KEY = re.compile(r"@\.env\s*(?:\[|\.\s*get\s*\()\s*\Z")


def _env_key(
    text: str, cursor: int, frame: PStringFrame, tokens: list[Token]
) -> EnvVar | None:
    """Inside the string of `@.env['…` or `@.env.get('…`: a variable name, as after
    `$`."""
    before = [t for t in tokens if t.end <= frame.start]
    for token in before[-6:]:  # `@ . env . get (` is six tokens
        if token.kind is Tok.SESSION and _ENV_KEY.match(text, token.start, frame.start):
            start = frame.string.body_start
            return EnvVar(text[start:cursor], False, False, Span(start, cursor))
    return None


class _Reader:
    def __init__(
        self, text: str, cursor: int, result: ScanResult, tokens: list[Token]
    ) -> None:
        self.text = text
        self.cursor = cursor
        self.result = result
        # the zero-width `PATH_CLOSE` ends a p-string: the others are statement markers
        self.real = [t for t in tokens if t.end > t.start or t.kind is Tok.PATH_CLOSE]
        self.prefix = ""
        end = len(self.real)
        if end and self.real[-1].end == cursor and self._is_name(self.real[-1]):
            self.prefix = self._text(self.real[-1])
            end -= 1
        self.before = self.real[:end]  # the tokens before the name being typed
        self.arrows = arrows(text, self.real)
        self.span = Span(cursor - len(self.prefix), cursor)

    def context(self) -> Context:
        before = self.before
        if before and before[-1].kind is Tok.ERROR:
            assert before[-1].diagnostic is not None
            return Nothing(before[-1].diagnostic.message)
        if before and before[-1].end == self.cursor and before[-1].kind in _FINISHED:
            return Nothing("nothing to complete here")
        if module := self._module():
            return module
        if before and self._is_dot(before[-1]):
            base = self._attribute_base(len(before) - 2)
            return (
                base if isinstance(base, Nothing) else Py(base, self.prefix, self.span)
            )
        return Py(Names(self._starts_statement()), self.prefix, self.span)

    def _starts_statement(self) -> bool:
        """Whether the name being typed is the first word of a Python statement."""
        top = self.result.stack[-1]
        if top.kind not in _STATEMENT_FRAMES:
            return False
        return not self.before or self.before[-1].kind in _BEFORE_STATEMENT

    # --- tokens -------------------------------------------------------------------

    def _text(self, token: Token) -> str:
        return self.text[token.start : token.end]

    def _is_name(self, token: Token) -> bool:
        return token.kind is Tok.PY and self._text(token).isidentifier()

    def _is_dot(self, token: Token) -> bool:
        return token.kind is Tok.PY and self._text(token) == "."

    # --- attributes ---------------------------------------------------------------

    def _attribute_base(self, i: int) -> PyBase | Nothing:
        """The base of the attribute after the `.` that follows ``self.real[i]``."""
        if i < 0:
            return _INFERENCE
        token = self.real[i]
        if token.kind is Tok.STATUS:
            return Typed(Result)
        if token.kind is Tok.SESSION:  # `@.` itself
            return Typed(AtSession)
        if token.kind is Tok.PATH_CLOSE:
            return Typed(Path)
        if token.kind is Tok.GLOB_CLOSE:  # a g-string: a list
            return Typed(list)
        if token.kind is Tok.CLOSE:
            return self._closed_form(i)
        if token.kind in _PIPES:  # `|> .name`: the shorthand for `it.name`
            return self._inferred(self._pipe_value(i))
        if self._is_name(token):
            return self._name_chain(i)
        return self._expr()

    def _expr(self) -> PyBase | Nothing:
        """The shadow of the expression before the `.` that precedes the name being
        typed (a call, a subscript, a literal, …), for inference."""
        dot = len(self.before) - 1
        shadow = shadow_of(self.text, self.cursor, self.real, dot)
        if isinstance(shadow, Nothing):
            return shadow
        return Expr(shadow)

    def _inferred(self, base: PyBase | Nothing) -> PyBase | Nothing:
        """``base``, or the shadow of the expression when the static reading gave up."""
        return self._expr() if base is _INFERENCE else base

    def _name_chain(self, i: int, *, infer: bool = True) -> PyBase | Nothing:
        """`a.b.c` ending at ``self.real[i]``; `it` after a value pipe is its value, as
        is the parameter of a stage lambda in its body."""
        names = [self._text(self.real[i])]
        while (
            i >= 2
            and self._is_dot(self.real[i - 1])
            and self._is_name(self.real[i - 2])
        ):
            i -= 2
            names.append(self._text(self.real[i]))
        names.reverse()
        if (
            i >= 2
            and self._is_dot(self.real[i - 1])
            and self.real[i - 2].kind is Tok.SESSION
        ):
            return self._session_chain(names, infer)
        if i >= 1 and self._is_dot(self.real[i - 1]):
            # the chain starts after a call or a subscript
            return self._expr() if infer else _INFERENCE
        pipe = binding_stage(self.text, self.real, self.arrows, names[0], i)
        if pipe is not None:
            if len(names) == 1:
                return self._inferred(self._pipe_value(pipe))
            return self._expr() if infer else _INFERENCE
        if (
            names[0] == "it"
            and len(names) == 1
            and i >= 1
            and self.real[i - 1].kind in _PIPES
        ):
            return self._inferred(self._pipe_value(i - 1))
        if names[0] in keyword.kwlist and names[0] not in ("None", "True", "False"):
            return _INFERENCE
        if names[0] in header_names(self.text, self.real):
            # a header of the line binds it (`for p in ps: p.na¦`): inference, with the
            # headers in the shadow
            return self._expr() if infer else _INFERENCE
        return Attr(tuple(names))

    def _session_chain(self, names: list[str], infer: bool) -> PyBase | Nothing:
        """The base after `@.` and the plain names ``names``: what each attribute of
        xoxo's session object is."""
        first, rest = names[0], names[1:]
        if first not in SESSION_ATTRIBUTES:
            return Nothing("`@.` has `env`, `imp` and `lastcmd`")
        if first == "imp":
            return Module(".".join(rest), members=bool(rest))
        if rest:
            return self._expr() if infer else _INFERENCE
        return Typed(EnvView if first == "env" else Result)

    def _closed_form(self, i: int) -> PyBase | Nothing:
        """The type of `$(…)` (text), `![…]` and `$[…]` (a Result) and `!(…)` (a Job)
        that ends at ``real[i]``."""
        depth = 0
        for j in range(i, -1, -1):
            kind = self.real[j].kind
            if kind is Tok.CLOSE:
                depth += 1
            elif kind in PAREN_OPENERS:
                depth -= 1
                if depth == 0:
                    return _FORM_TYPES.get(kind, _INFERENCE)
        return _INFERENCE

    def _pipe_value(self, i: int) -> PyBase | Nothing:
        """The value that the value pipe at ``real[i]`` passes on."""
        pipe = self.real[i]
        if self._is_stage_of_unix_stage(pipe):
            return Typed(str) if pipe.kind is Tok.VPIPE else _INFERENCE
        if pipe.kind is not Tok.VPIPE or i == 0:
            return _INFERENCE
        left = self.real[i - 1]
        if left.kind is Tok.PATH_CLOSE:
            return Typed(Path)
        if left.kind is Tok.GLOB_CLOSE:
            return Typed(list)
        if not self._is_name(left) or self._in_stage_lambda(i - 1):
            return _INFERENCE
        base = self._name_chain(i - 1, infer=False)
        # a chain that is itself the result of an earlier pipe is not a plain name
        start = i - 1 - 2 * (len(base.chain) - 1) if isinstance(base, Attr) else i
        if start >= 1 and self.real[start - 1].kind in _PIPES:
            return _INFERENCE
        return base

    def _in_stage_lambda(self, i: int) -> bool:
        """Whether ``real[i]`` is in the body of a lambda applied to a pipe's value."""
        return any(
            a.index < i < a.end and stage_pipe(self.text, self.real, a) is not None
            for a in self.arrows
        )

    def _is_stage_of_unix_stage(self, pipe: Token) -> bool:
        """Whether ``pipe`` opened a Python stage after a Unix pipeline."""
        return any(
            f.kind is FrameKind.P_REGION
            and f.opener is pipe.kind
            and f.start == pipe.start
            for f in self.result.stack
        )

    # --- imports ------------------------------------------------------------------

    def _module(self) -> Context | None:
        """`import a.b`, `from a.b import c`: module names."""
        words = self._statement_tokens()
        if not words or self._text(words[0]) not in ("import", "from"):
            return None
        texts = [self._text(t) for t in words]
        if texts[0] == "from" and "import" in texts:
            if texts[-1] == "as" or (len(texts) > 2 and texts[-2] == "as"):
                return Nothing("a new name")
            module = "".join(texts[1 : texts.index("import")])
            return Py(Module(module, members=True), self.prefix, self.span)
        if "as" in texts[1:]:
            return Nothing("a new name") if texts[-1] == "as" else None
        # the dotted name after the last comma (or after `import` / `from`)
        start = max(
            (i for i, t in enumerate(texts) if t in (",", "import", "from")), default=0
        )
        chain = texts[start + 1 :]
        if chain and chain[-1] == ".":
            return Py(Module("".join(chain[:-1])), self.prefix, self.span)
        if chain and chain[-1] != "." and self.prefix == "":
            return None  # a finished name: nothing is being typed
        return Py(Module("".join(chain)), self.prefix, self.span)

    def _statement_tokens(self) -> list[Token]:
        """The Python tokens of the statement before the name being typed."""
        region = next(
            (f for f in reversed(self.result.stack) if f.kind is FrameKind.P_REGION),
            None,
        )
        if region is None:
            return []
        return [
            t
            for t in self.before
            if t.start >= region.start and t.kind in (Tok.PY, Tok.PY_OPEN)
        ]
