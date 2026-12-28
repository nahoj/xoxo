"""Fixed word lists of the scanner.

The lists are fixed by the specification, not taken from the running interpreter, so
that the meaning of a script does not change with the Python version.
"""

import re

# Names that the compiler makes up in the Python text of a region: `__xh{n}__`
# stands for a hole, the others for value pipes, subshells and groups. A user name of
# this form would be taken for one of them, so the parser refuses it (T7.10).
RESERVED_NAME = re.compile(
    r"(?<!\w)(?:__xh\d+__|__xoxo_(?:vp|lp|up|dot|paren)__)(?!\w)"
)

# Words that make a statement Python when they start it: the **Keywords.** paragraph of
# docs/language/reference.md (a test checks that the two agree).
STATEMENT_KEYWORDS = frozenset(
    {
        "False", "None", "True", "assert", "async", "await", "break", "case",
        "class", "continue", "def", "del", "elif", "else", "except", "finally",
        "for", "from", "global", "if", "import", "lambda", "match", "nonlocal",
        "not", "pass", "raise", "return", "try", "type", "while", "with", "yield",
    }
)  # fmt: skip

# Soft keywords: a statement only before a blank and what they take (`export X`,
# `local -x X`, `syntax.starts`); `export = 1` and `export(x)` are Python's.
SOFT_STATEMENT_KEYWORDS = frozenset({"export", "local"})
# What completion offers for them: `local` alone is refused.
SOFT_STATEMENT_STARTS = ("export", "local -x")

# Statement-starting words whose first `:` at depth 0 ends a compound header.
HEADER_KEYWORDS = frozenset(
    {
        "if", "elif", "else", "while", "for", "with", "def", "class", "try",
        "except", "finally", "match", "case", "async",
    }
)  # fmt: skip

# Words that start the next clause of a compound statement.
CLAUSE_KEYWORDS = frozenset({"elif", "else", "except", "finally"})

# Words that could continue the Python of a line (operators, the conditional,
# `with … as`, the clause words): an error as an unquoted word of a `$ ` command that
# follows Python code on its line (T17.1). Not `keyword.kwlist`: the
# other keywords stay words (`if a: $ type ls`).
CONTINUATION_WORDS = frozenset(
    {
        "and", "or", "not", "in", "is", "if", "else", "elif", "except", "except*",
        "finally", "as",
    }
)  # fmt: skip

# Words after which a `$ ` open form is legal inside Python text (`in` only in the
# header of a `for`).
OPEN_FORM_AFTER = frozenset(
    {
        "return", "if", "elif", "while", "in", "with", "not", "and", "or",
        "==", "!=", "<", "<=", ">", ">=", "is",
    }
)  # fmt: skip
