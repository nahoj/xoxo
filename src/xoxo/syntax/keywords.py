"""Fixed word lists of the scanner (ARCHITECTURE.md §7.3, §7.4).

The lists are fixed by the specification, not taken from the running interpreter, so
that the meaning of a script does not change with the Python version.
"""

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

# Words after which a `$ ` open form is legal inside Python text (`in` only in the
# header of a `for`).
OPEN_FORM_AFTER = frozenset(
    {
        "return", "if", "elif", "while", "in", "with", "not", "and", "or",
        "==", "!=", "<", "<=", ">", ">=", "is",
    }
)  # fmt: skip
