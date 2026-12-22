"""Where xoxo and OSH (Oils) take the same side against bash, pinned.

One row per behaviour of `project/NOTES/2026-11-20_osh-differences-study.md`: OSH's
`known-differences.md` and `strict:all`. A row here is a rule that must not drift back
to bash's silent guess. `xoxo -c` as a subprocess, as in `test_scripts.py`.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e

# (code, expected stdout, expected status, a part of the expected stderr)
ROWS = [
    # strict_glob-like (failglob) and word evaluation: nothing is guessed
    ("echo *.nomatch_xoxo", "", 1, "no match for '*.nomatch_xoxo'"),
    ("echo $UNSET_XOXO", "", 1, "$UNSET_XOXO is not set"),
    ('p = "*"\necho @(p)', "*\n", 0, ""),  # a substituted value is never a glob
    ('echo $(echo "*")', "*\n", 0, ""),
    ("echo ~nosuchuser_xoxo", "", 1, "`~nosuchuser_xoxo`: no such user"),
    ("echo ~nosuchuser_xoxo/x", "", 1, "no such user"),
    ("echo a=~nosuchuser_xoxo ~-", "a=~nosuchuser_xoxo ~-\n", 0, ""),
    # strict_argv, strict_arg_parse
    ("$ @([])", "", 1, "the command expands to no word"),
    ("cd /tmp /usr", "", 1, "cd takes 0 or 1 arguments"),
    # strict_control_flow: keywords, checked before anything runs
    ("break", "", 1, "'break' outside loop"),
    ("return", "", 1, "'return' outside function"),
    # strict_errexit: failure is checked in the statement, not by a flag
    (
        "def f():\n    $ false\n    print('after')\nif f(): print('t')",
        "",
        1,
        "false: exit status 1",
    ),
    ("def f(): $ true\n@ f() || echo x", "", 1, "`||` is only valid in a Unix list"),
    ("(false; echo in) || echo x", "in\n", 0, ""),  # bash's rule, lexical
    # `$((` is always arithmetic's, never a subshell in a capture
    ("echo $((1+2))", "", 1, "`$((…))` is bash's arithmetic"),
    ("echo $((cd /tmp && pwd))", "", 1, "`$((…))` is bash's arithmetic"),
    ("echo $( (echo hi) )", "hi\n", 0, ""),
    ("((true || false) && true); echo $?", "0\n", 0, ""),
    # no lastpipe, no `mapfile` (`read` is a program on macOS): the last stage in the
    # shell is `|>`
    ("echo hi | mapfile x", "", 127, "mapfile: command not found"),
    ("x = $(echo hi)\n@ print(x)", "hi\n", 0, ""),
    # brace expansion follows bash, not OSH's all-or-nothing (an unescaped unmatched
    # `{` is an error since 2026-11-22: brackets match in U)
    ("echo {a,b}\\{", "a{ b{\n", 0, ""),
    ("echo {a,b}{", "", 1, "unclosed `{`"),
    # no extended globs: the error says what to write
    ("echo *.@(py|md)", "", 1, "hint: xoxo has no extended globs"),
    # `@name` is a value; a NameError says how to get the text (T36.1)
    ("x = 'v'\necho @x/ 'a'@x", "", 1, "text glued to `@x`"),
    ("x = 'v'\necho @x 'a'@x", "v av\n", 0, ""),
    ("echo @nosuch_xoxo", "", 1, "hint: `@nosuch_xoxo` is the value of `nosuch_xoxo`"),
]


@pytest.mark.parametrize(("code", "stdout", "status", "stderr"), ROWS)
def test_row(xoxo, code: str, stdout: str, status: int, stderr: str) -> None:  # type: ignore[no-untyped-def]
    done = xoxo("-c", code)
    assert (done.stdout, done.returncode) == (stdout, status)
    assert stderr in done.stderr


def test_command_skips_an_alias_and_names_what_it_did_not_find(xoxo) -> None:  # type: ignore[no-untyped-def]
    code = (
        '@ aliases["ls"] = "echo ALIAS"\n'
        "ls /dev/null\n"
        "command ls /dev/null\n"
        "command -v cd\n"
        "command nosuch_xoxo\n"
    )
    done = xoxo("-c", code)
    assert done.stdout == "ALIAS /dev/null\n/dev/null\ncd\n"
    assert done.returncode == 127
    assert "xoxo: nosuch_xoxo: command not found" in done.stderr


@pytest.mark.parametrize(
    ("data", "line", "byte"),
    [(b"echo \xff\n", 1, "0xff"), (b"echo a\necho b\n\xc3(\n", 3, "0xc3")],
)
def test_a_source_file_that_is_not_utf8_is_one_line(  # type: ignore[no-untyped-def]
    xoxo, tmp_path: Path, data: bytes, line: int, byte: str
) -> None:
    script = tmp_path / "bad.xo"
    script.write_bytes(data)
    done = xoxo(str(script))
    assert done.returncode == 2
    assert done.stdout == ""
    assert (
        done.stderr == f"xoxo: {script}: line {line}: not valid UTF-8 (byte {byte})\n"
    )
