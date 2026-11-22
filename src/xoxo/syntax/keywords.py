"""Fixed word lists of the scanner (ARCHITECTURE.md §7.3, §7.4).

The lists are fixed by the specification, not taken from the running interpreter, so
that the meaning of a script does not change with the Python version.
"""

import re

# Names that the compiler makes up in the Python text of a region (A§9.2): `__xh{n}__`
# stands for a hole, the others for value pipes and groups. A user name of this form
# would be taken for one of them, so the parser refuses it (T7.10).
RESERVED_NAME = re.compile(r"(?<!\w)(?:__xh\d+__|__xoxo_(?:vp|lp|up|it|paren)__)(?!\w)")

# Words that make a statement Python when they start it. The spec's list minus `and`,
# `as`, `in`, `is`, `or`, which cannot start a Python statement.
STATEMENT_KEYWORDS = frozenset(
    {
        "False", "None", "True", "assert", "async", "await", "break", "case",
        "class", "continue", "def", "del", "elif", "else", "except", "finally",
        "for", "from", "global", "if", "import", "lambda", "match", "nonlocal",
        "not", "pass", "raise", "return", "try", "type", "while", "with", "yield",
    }
)  # fmt: skip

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
# follows Python code on its line (decision 105, T17.1). Not `keyword.kwlist`: the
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
