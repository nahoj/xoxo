# Decisions

What is not done, and reasons that do not fit in a comment or a test; numbered, and code, tests and docs cite them as "decision N". What goes here and how short: AGENTS.md (entries 1–30 are the model).

An entry states what is built. Before changing a behaviour, search here for it. "Interim" in older entries means what was built; new entries do not use it.

    ## N. Topic

    The choice, in a line or two.

    Options: the others, if worth naming. Why: the reason. By: the PO | an agent, date.

## 1. Running on xonsh

Bypass `Execer`; own Python AST; call only `run_subproc(…, captured="hiddenobject")`. xonsh's `Execer` stays `XSH.execer` for xonsh code.

Why: E1; no xonsh parser on the path; avoids two front ends on one execer (review R5).

Refs: §13, first session. By: an agent, from the spec or a review.

## 2. Stream wiring

Captures, `2>` over every command, stdin values: redirections to temp-file paths. Never xonsh's capture modes.

Why: E2; avoids xonsh's threadable/PTY guessing; one mechanism.

Refs: §3.3, §4.3, §8.3. By: an agent, from the spec or a review.

## 3. Current destination

fd 0/1/2 swap with `dup2` for the dynamic extent; flush `sys.stdout` before each pipeline. No `ContextVar`/`sys.stdout` proxy.

Why: E4; covers children, `print`, aliases at once (review R2). Output of other user threads during a capture goes to the capture.

Refs: §3.3, §12. By: an agent (§12 wording).

## 4. REPL

Own ptk `PromptSession`; reuse xonsh terminal/job control only.

Why: `PromptToolkitShell` is tied to the execer in `default`, `_push`, the Enter binding and its completer (E6, E8).

Refs: –. By: an agent, from the spec or a review.

## 5. History

prompt_toolkit's defaults only: `FileHistory`, `AutoSuggestFromHistory`, its search; no xonsh history backend, nothing beyond (PO, 2026-11-16: uses atuin).

Why: Simple; xonsh's history is coupled to its shell.

Refs: §13; `docs/interactive.md`. By: the PO.

## 6. Python version

`>=3.13` (the PO: 3.12 dropped on 2026-11-18, T12.0c, its measurements in §13 are history; 3.13 kept on 2026-11-19, its suite run but not `-m perf`).

Why: PEP 701 lexing matches `ast.parse` on both versions (a t-string is 3.14's: Python's own error on 3.13); no spec change needed for rule 1.

Refs: §6, completion S2. By: an agent, from the spec or a review.

## 7. `&&`/`||` legality and P operands

List context (review C1); an operand followed by `&&`/`||` must end in U; `@ X` only as last operand; OPEN-I disappears.

Why: review O-IJ; `make && @ notify()` still works.

Refs: §3.1, §7, OPEN-I, OPEN-J (blocker C1); `../../docs/language_tour.md`. By: an agent.

## 8. `L &`

`&` only on a statement that is one pipeline of commands; the same restriction for `!(p)` (decision 57, was `?(p &)`). `a && b &`, `( … ) &` are errors.

Why: cwd is process-global; no fork (review R1).

Refs: §4.2 (blocker R1); `../../docs/language_tour.md`. By: an agent.

## 9. OPEN-A

Whole list.

Why: spec draft, review

Refs: §4.1. By: an agent, from the spec or a review.

## 10. OPEN-B

bash: equal precedence, left associative.

Why: spec draft, review O-B

Refs: §3.1; `../../docs/language_tour.md`. By: an agent, from the spec or a review.

## 11. OPEN-H

Coconut's level (just above `|`).

Why: spec draft; enables Appendix A

Refs: §6.2; `../../docs/language_tour.md`. By: an agent, from the spec or a review.

## 12. OPEN-G

One level, left associative; chained `<|` is an error.

Why: review O-G

Refs: §6.2; `../../docs/language_tour.md`. By: an agent.

## 13. OPEN-K

**Superseded by decision 57.** Was: `?(L)` and target-less `>`, `2>`, `&>` in; `?>` out of the MVP (review P6: one space truncates a file); `.outerr` dropped.

Why: review O-K, R4

Refs: §4.3. By: an agent, from the spec or a review.

## 14. OPEN-E

As stated, plus: lone `$` literal in `"…"`; `@(list)` in `"…"` is an error; `${NAME:-x}` default is literal without whitespace or `}`; bare-word `\` escapes only U-special characters (`rg \bfoo\b` works; since decision 186, any ASCII character but a letter or a digit); a string prefix glued to a quote (`f"…"`) is an error, and since decision 152 the p prefixes too (`echo p"x"`; the hint is ``use `@(p"…")` for a path``), and since decision 154 the g prefixes (`echo g"x"`; the hint is "a word is a glob already: write it without `g` and the quotes").

Why: review G5, G6, G7; language.md "\ sans quotes"

Refs: §5.2; `../../docs/language_tour.md`. By: an agent.

## 15. OPEN-F

`@@` only as the first statement of a file; no `$$`; nothing at the prompt.

Why: keeps rule 1 per file (review O-F, A5)

Refs: §2; `../../docs/language_tour.md`. By: an agent.

## 16. OPEN-1

Yes, with the first word lexed by U rules; `a, b = …`, `d[a + b] = …`, `x: int = …` at top level are errors with hint `@ `.

Why: review P2

Refs: §2. By: an agent, from the spec or a review.

## 18. OPEN-8

**Statement rule and "never raise" for `![…]` and `Job.wait()` superseded by decisions 188 and 189.**

Never raise: `![…]`, `Job.wait()`, `$ L` as value, `! p`, non-last operands of `&&`/`||`. Always raise `CommandError`: `$(L)` whose value is a failed `Result`; a failed pipeline left of `|>` or `|$`. In scripts, blocks and functions, raise when the last operand fails (bash `set -e`, static); at the interactive top level never raise, set `$?`. Command not found: `Result` with rc 127; expansion errors: exceptions.

Why: review O-8; YSH does the same for `$(…)` (Oils study)

Refs: §9.2; `../../docs/language_tour.md`. By: an agent.

## 19. OPEN-M

Out of the MVP (PO: sugar later).

Why: PO

Refs: §5.1. By: an agent, from the spec or a review.

## 20. Statement keywords

A keyword counts when followed by whitespace, `:`, `(`, `;` or EOL. `and as in is or` removed from the list. `type`/`match` stay P (settled); review's `type`-lookahead proposal not adopted.

Why: review P1; `as -o x.o x.s` keeps working

Refs: §2, review P1. By: an agent.

## 21. Display rule

Display when the root is a P node or a value pipe ending in P and the value is not `None`; pipelines, groups, `&&`, `||`, `|$`, `p <| x` display nothing.

Why: fixes the spec's own example

Refs: §9.3, review C2; `../../docs/language_tour.md`. By: an agent.

## 22. Newline in groups

Inside `( … )`, `$(`, `![`, `!(`: newline = `;` (unless continued); `$(a; b)` allowed.

Why: bash

Refs: review G1. By: the PO.

## 23. Group redirections

`<`, `>`, `>>`, `2>`, `2>>`, `&>`, `&>>` on groups (fd swap of 0/1/2).

Why: free with decision 3

Refs: review G2. By: an agent, from the spec or a review.

## 24. Signal statuses

`returncode = 128 + n` for a signal (xonsh gives `-n`, E8).

Why: bash users read `$?`

Refs: review G10; `../../docs/language_tour.md`. By: an agent.

## 25. `x |> f` evaluation order

`F(X)` as written in §12 (`f` evaluated first).

Why: the spec is the reference; changing it later touches one lowering rule

Refs: §12, review C5; `../../docs/language_tour.md`. By: an agent.

## 26. `await`/`yield`/`:=` in a function side or `$(…)`

Compile error.

Why: lambdas would misbehave silently

Refs: review G4; `../../docs/language_tour.md`. By: an agent, from the spec or a review.

## 27. `.out`/`.err`

Decoded (UTF-8, `surrogateescape`), not stripped. `$(…)` and `p |> f` values are stripped (§8.2).

Why: keeps raw data available

Refs: review G10. By: an agent, from the spec or a review.

## 28. `2>&1`, `1>&2` order

`2>&1` merges into wherever stdout finally goes, whatever the order (xonsh): `2>&1 > f` differs from bash. `1>&2` goes to the stderr the command started with, whatever the order: `2> f 1>&2` sends stdout to the terminal (bash: to `f`); `1>&2 2> f` is as in bash.

Why: xonsh's semantics, pinned by compat tests. Rewriting `2> f 1>&2` into `> f 2>&1` was considered: it fixes only a spelling nobody writes.

Refs: §5.4; `../../docs/language_tour.md`. By: an agent.

## 29. Expansion order

All words of a pipeline are expanded left to right before any command starts.

Why: deterministic; both runtimes can do it

Refs: §3.3, review G12. By: an agent, from the spec or a review.

## 30. `$?`

Set by every pipeline when it ends, and by nothing else.

Why: bash

Refs: review C6; `../../docs/language_tour.md`. By: an agent, from the spec or a review.

## 31. Brace expansion

Error "not implemented yet" in the MVP; implemented by decision 109.

Why: principle 5

Refs: §5.1. By: an agent, from the spec or a review.

## 32. Globbing details

`glob.glob(recursive=True)`, sorted; unmatched `[`/`]` and `[]` literal; a word containing `://` is not globbed.

Why: `curl https://x/api?a=1`

Refs: review G8; `../../docs/language_tour.md`. By: an agent.

## 33. `&` followed by text

`&` ends a statement as `;` does, so `L1 & L2` runs `L1` in the background and then `L2` (bash). The typo `make 2> &1` stays an error: a redirection with no target, whose hint is `2>&1` without spaces.

Options: an error for any text after `&` (built until T36.9). Why: the PO's wish (2026-12-08); a U `&` has no other reading, and the typo is caught by the missing target. By: the PO, T36.9.

## 34. `@(x)` alone at top level

Error with hints `$ @(x)` / `@ x`.

Why: silent wrong reading otherwise

Refs: review P6; `../../docs/language_tour.md`. By: an agent.

## 35. Builtins

xonsh's aliases as they are; no xoxo registry yet. xonsh decorator aliases: decision 58.

Why: no speculative abstraction

Refs: §13. By: an agent, from the spec or a review.

## 36. Configuration

`~/.config/xoxo/rc.xo` (xoxo syntax); `~/.xonshrc` and xontribs not loaded; settings in `xoxo.config`.

Why: xonsh rc files are xonsh syntax

Refs: –; `docs/interactive.md`, `docs/config.md`. By: an agent.

## 37. Script arguments

`sys.argv` in P.

Why: no positional parameter syntax yet

Refs: review G9; `../../docs/language_tour.md`. By: an agent, from the spec or a review.

## 38. One-line nested compound statements

Out of the MVP (`if a: if b: x()` and `else` binding); a simple statement after a header is in. Post-MVP: M9 designs them (a SPEC section and decisions to confirm first) and implements them. Designed in T9.1: decisions 91–96.

Why: needs a rewrite to indented blocks

Refs: §2. By: an agent, from the spec or a review.

## 39. Arrow lambdas

Out (error "not implemented yet"). When built: `x => expr` and `(x, y) => expr` are `lambda x: expr` and `lambda x, y: expr`, with the precedence of `lambda`.

Why: cover grammar; review P8 open points

Refs: §6.3. By: an agent, from the spec or a review.

## 40. Awaitable jobs

Out; `Job.wait()` only.

Why: PO

Refs: §13. By: an agent, from the spec or a review.

## 41. Top-level `f(x)` without `@ `

A statement whose first word contains an unquoted `(` other than `$(`, `@(`, or starts with `![`, is P (§7.3 rule 6).

Why: the most frequent xonsh habit; the text was an error before, so nothing that ran changes meaning

Refs: review A3, spec §2; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 42. Subshell contents

Restore cwd, env, dirstack and umask; `exit` inside returns its status.

Why: review R6, G11

Refs: §4.4, review G11; `../../docs/language_tour.md`. By: an agent, from the spec or a review.

## 43. Spec edits suggested by the completion study

Treated as already made in this design: `|` switches to U only in U; OPEN-1 look-ahead stated; §11 is normative via the context table; P lexing pinned (decision 6).

Why: completion study §3.4

Refs: §1, §2, §6, §11. By: an agent (spec text).

## 44. Analysis budget (F1)

≤ 1 ms p99 per keystroke whatever the buffer size, through line-start checkpoints and a scan cache (§7.1, §13.8); full scans stay linear (≈ 1 µs/char).

Why: M2 measured 2.7 ms p99 on 2 kB; constant-factor tricks stay linear and duplicate rules in the scanner.

Refs: completion study §1.2. By: an agent.

## 45. `NAME=value` values

Tilde at the start and substitutions; no globbing; exactly one string.

Why: bash does not glob assignments; a glob there is almost always a mistake

Refs: §3.2, §5.1; `../../docs/language_tour.md`. By: an agent.

## 46. Redirections xonsh cannot run

Compile errors "not implemented yet" for what xonsh cannot run: stdout redirected on a command followed by `|`/`|&` (`a > f | b`), stdin redirected after one, one fd redirected twice in a command. A written redirection overrides the wiring of `|&`, captures and stdin values for its fd (`a 2> f |& b` runs).

Why: xonsh refuses them at run time, after earlier statements ran; a static error has carets (principle 5). `2>&1 >/dev/null | b` is `@ $(a |-eO) |$ b` (decisions 57, 158).

Refs: §3.3, §5.4. By: an agent.

## 47. `<<<` word

Tilde and substitutions; no globbing (as decision 45).

Why: A here-string is text, not a path; bash does not glob it. The letter of §5.3 made `cat <<< a*` a "no match" error (M3).

Refs: §5.3, §5.4; `../../docs/language_tour.md`. By: an agent.

## 48. Tab on an empty command name

Ask first, like bash's "Display all N possibilities? (y or n)", then list every command.

Why: 5.3k names are noise, and they are the one F2 case near its budget (§13.8): it is paid only after "y".

Refs: completion study §1.2 (F2). By: the PO, 2026-11-16.

## 49. Exit status of a script stopped by a failure

The failed command's status (`CommandError.returncode`), as bash `set -e`; any other uncaught error gives 1.

Why: bash scripts and CI read it

Refs: §9.2, decision 18; `../../docs/language_tour.md`. By: an agent.

## 50. Group redirections

Applied by xoxo in the written order (bash's): `( … ) 2>&1 > f` leaves stderr on the terminal, unlike a command's `2>&1 > f` on xonsh (decision 28).

Why: groups use xoxo's own fd swap (decision 3); mimicking xonsh's order there would copy a deviation into new code.

Refs: review G2, decision 28; `../../docs/language_tour.md`. By: an agent.

## 51. `CommandError` base class

Subclass of `subprocess.CalledProcessError` (`returncode`, `cmd`, `output`, `stderr` filled from the `Result`), still carrying `.result`.

Why: xonsh raises `CalledProcessError`, so `except CalledProcessError:` in xonsh code and habits keeps working; standard Python name for the same thing (`XONSH.md`, xonsh comparison 2026-11-17).

Refs: §13, decision 18; `../../docs/language_tour.md`. By: an agent.

## 52. Reserved xonsh forms

**`$[…]` superseded by decision 163** (the uncaptured form).

Errors with the xoxo form as hint: a word starting with `$[` or `@$(` (`![`, `!(` became forms, decision 57); a command whose first word starts with `$NAME=` (xonsh: `$NAME='v' cmd`).

Why: These ran silently as something else (`@` plus the output, a command named `![cmd`); principle 5 wants the error so the sugar can come later.

Refs: §3.2, §5.1, §6.4; `../../docs/language_tour.md`. By: an agent.

## 53. Mode after `;`

The statement after `;` defaults to the mode the previous one started in; sigils, keywords, assignments and calls still apply. At a line start, the context's default again.

Why: `@ x = 3; print(x)` and `$ make; echo done` (in a block) read as written; still lexical.

Refs: spec §2; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 54. `Result` field names

`.returncode` and `.pipestatus`; `.rc` and `.rcs` removed, no alias. `repr`: `<returncode=0>`.

Why: xonsh's `CommandPipeline` and Python's `CompletedProcess`/`CalledProcessError` (decision 51) use these names.

Refs: spec §6.1, §13; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 55. `$LAST_RETURN_CODE`

An `int` env var set wherever `$?` is set (decision 30), in scripts too.

Why: xonsh prompt habits and tools read it; one line where `$?` is set.

Refs: spec §6.1; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 56. `source`

`source FILE` runs a xoxo file in the current session (T11.5, built; details in decision 100). `source-xonsh` runs a xonsh file (xonsh's `source`), `source-bash` stays xonsh's.

Why: a xoxo shell sources xoxo; compat names as xonsh does with `source-bash`.

Refs: spec §13; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 57. Capture forms

**`!(p)`'s default (nothing captured) superseded by decision 192.**

**Flag placement superseded by decision 158** (`$(L |-e)`, was `$(-e L)`).

**"`$[…]` stays an error" superseded by decision 163.**

`$(L)`: `str` (stdout). `![L]`: `Result`, waited for. `!(p)`: `Job`, not waited for. `L` must end in U. A flag word after the bracket picks streams: `o` stdout, `e` stderr (lowercase adds to the default, uppercase removes); `$(-e L)` merges both in order. Reading an uncaptured `.out`/`.err` is an error with a hint. Removed: `?(…)`, `?>`, target-less captures; `$[…]` stays an error.

Why: One type per form and a constant capture behaviour (no threadable guessing, no `@thread`); removes the traps of decision 13. Streaming comes later, through `Job`.

Refs: spec §1, §4.1–§4.3, §7, §12; A§6, §7, §8, §9.4, §10.1, §10.3; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 58. Decorator aliases

Not supported. `@name` followed by more text on the line is an error whose hint gives the xoxo form (`@json curl …` → `curl … |> json.loads`; `@thread`: nothing needed). Python decorators alone on their line are P, as before.

Why: Their roles (capture mode, failure mode, output conversion) are covered by decisions 57, 18 and value pipes; keeps `@name` free.

Refs: spec §2. By: the PO, 2026-11-17.

## 59. `~` after `=`

Tilde expansion at the start of a word and after any unquoted `=` (`--prefix=~/x`), as xonsh.

Why: `./configure --prefix=~/.local` works; superset of bash's assignment-like rule.

Refs: spec §5.1; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 60. Default prompt

`xoxo$ ` (configurable).

Why: tells xoxo from bash at a glance (PO). Docs still write examples after `$ `, which pastes as the U sigil.

Refs: §12; `docs/interactive.md`. By: the PO, 2026-11-17.

## 61. xonsh's named redirections

Errors with the bash spelling as hint: a word exactly `o`, `e`, `a`, `out`, `err`, `all` glued to `>`/`>>`, and `e>o`-style words (two names around `>` or `>&`).

Why: Bash reads `e> f` as the argument `e`; silent for a xonsh user. Only nushell shares the names; bash, zsh, YSH, elvish, fish use fd numbers (round 2 note §5).

Refs: spec §5.4; `../../docs/language_tour.md`. By: the PO, 2026-11-17.

## 62. First-word look-ahead across lines

The statement-start look-ahead (§7.3 rules 4 and 6) stops at the end of the line inside a `$(…)` or `@(…)` of the first word, closed or not, as it does inside quotes.

Why: The tokens before a line-start checkpoint must not depend on later lines (`ScanCache` kept a stale `STMT_P`); `$(a⏎b) = 1` is not a sensible assignment.

Refs: §2 rule 1, decision 44 (T6.10a). By: an agent.

## 63. A P statement that is a chain ending in U

`@ rows |> json.dumps |$ jq .` and `@ f(x) |$ cmd` outside the interactive top level are checked like a U statement (`O.check`); at the prompt they are not displayed (decision 21).

Why: The value is a `Result`; whether the chain was written after `@ ` should not decide whether a failing `jq` stops a script.

Refs: §9.2, decision 18 (M6 review); `../../docs/language_tour.md`. By: an agent.

## 64. xonsh's decorator aliases

Removed from `XSH.aliases` at backend start (every alias whose name starts with `@`).

Why: Decision 58 makes `@name …` an error, but `$ @thread cmd` still reached them; `$ @error_raise false` printed a xonsh traceback and completion offered `\@error_ignore`.

Refs: decision 58 (M6 review). By: an agent.

## 65. rc file

`$XDG_CONFIG_HOME/xoxo/rc.xo`, interactive shell only, run as a script (failure rules of scripts) in the user namespace before the first prompt; an error is reported and the shell starts anyway; `--no-rc` skips it.

Why: bash's `.bashrc` rule; a broken rc must not lock the user out.

Refs: decision 36, spec §13 (M6 review); `docs/interactive.md`, `docs/config.md`. By: an agent.

## 66. Background job notices

Only for `p &` at the interactive shell: `[N] PID` at start, `[N]+  Done  cmd` before the next prompt (bash's format, xonsh's job numbers); xonsh's job-dict line is suppressed; `!(p)` jobs get none; a finished `p &` does not set `$?`.

Why: xonsh prints a `repr` of its job dict; bash's lines are what users read.

Refs: §4.2 (M6 review); `docs/interactive.md`. By: an agent.

## 67. `$?` after an error reported at the prompt

Interim: a run-time error other than `CommandError` sets `$?` to `<returncode=1>`; after a `CommandError` it is the failed command's `Result`; a syntax error leaves it alone. Options: (a) the interim; (b) decision 30 as written: only pipelines set `$?`; (c) bash: syntax errors set it too (2).

Why: (a) makes `$?` say "the last input failed" for anything that ran; (b) is the letter of decision 30; (c) is bash.

Refs: decision 30, spec §6.1 (M6 review); `../../docs/language_tour.md`. By: the PO.

## 68. ^C in a script

No traceback; xoxo closes the session, restores SIGINT's default and kills itself with SIGINT, so the caller sees a death by SIGINT (130 in a shell, which lets a calling loop stop).

Why: what bash and well-behaved tools do.

Refs: spec §13 (M6 review; open since M1); `../../docs/language_tour.md`. By: the PO.

## 69. Standard input not a terminal

`xoxo` with no `-c` and no FILE, whose stdin is not a terminal, reads stdin to the end and runs it as a script `<stdin>` (no rc, no prompt).

Why: bash and python do; today prompt_toolkit warns "Input is not a terminal" and draws prompts and blank lines around the output.

Refs: (M6 review). By: an agent.

## 70. Command not found

One line `xoxo: NAME: command not found` on the current stderr, status 127, in the REPL and in scripts; nothing from xonsh (its message, traceback hint, suggestions). In a script the failure rule then applies as for any failure. Where the line goes and the hints: decision 73.

Why: A missing command printed three lines from xonsh, one localized; bash prints one.

Refs: decision 18 (M6 review); `../../docs/language_tour.md`. By: an agent.

## 71. Call before P2 error

A call in the first word (rule 6's condition) wins over the P2 "assignment target" error: the statement is P and Python reports what is wrong. `print(1, 2, sep = "-")` and `d[f(a), b] = 1` run; `d[a + b] = 1`, `a, b = …`, `x: int = …` still give the error.

Why: T7.0d's rule 6 met rule 4's look-ahead: a keyword argument was read as a target (found by the rule-1 property).

Refs: §7.3 rules 4 and 6 (T7.6a). By: an agent.

## 72. `history`

xonsh's `history` alias is removed (it only said that xonsh's history backend was not ready, with xonsh `@events` advice); `history` is then a command not found, with decision 73's hint.

Why: xoxo has no xonsh history.

Refs: decision 5 (M7 review); `docs/interactive.md`. By: an agent.

## 73. Command not found: where and what

The line goes where the command's stderr goes (`2> f`, `&> f`, a capture's file), else to the current fd 2. One `hint:` line follows for a name bound in the user namespace (`@ x`) and for bash names xoxo lacks (`export`, `alias`, `unset`, `history`, `type`, `local`, `declare`, `1+2`, `d[a]`, …), with the xoxo spelling.

Why: bash writes the message to the command's stderr (`cmd 2>/dev/null || echo missing` is a common probe); `x |> len` ran a command `x` with no word of why; users type `export` and `alias`.

Refs: decision 70 (M7 review); `../../docs/language_tour.md`. By: an agent.

## 74. Job lines

`jobs`, `fg`, `bg` print bash's lines (`[1]+  Stopped                 sleep 30`), not xonsh's job dicts, and take bash's `%N`, `%+`, `%-` besides xonsh's `N`, `+`, `-`; `fg` gives the job's status. A job that ended is not listed by `jobs`; the notice before the prompt reports it.

Why: decision 66's notices are bash's; xonsh's `jobs` printed `{'num': 1, …}` and `fg` then ^C left `$?` at 0.

Refs: decision 66 (M7 review); `docs/interactive.md`. By: an agent.

## 75. `cd -`

Prints the directory it changed to, as bash (xonsh prints nothing). Before any `cd`, bash's `cd: OLDPWD not set` and status 1 (T9.0c; xonsh's `$OLDPWD` starts as `.`, so T8.0c's `cd -` printed `$PWD`).

Why: the user sees where `-` led.

Refs: (M7 review). By: an agent.

## 76. Enter during ^R

Ends the search, moves the cursor to the end and acts as Enter there: a complete line runs, as in bash.

Why: ptk's own Enter only ended the search; the cursor stayed at the match, so the next Enter inserted a newline.

Refs: decision 5 (M7 review); `docs/interactive.md`, `docs/keys.md`. By: an agent.

## 77. `$LAST_RETURN_CODE` in the environment

An ordinary variable: offered after `$`, exported to child processes.

Why: xonsh does the same: its interactive shell sets it in `XSH.env`, whose `detype` exports ints.

Refs: decision 55 (M7 review). By: an agent, from the spec or a review.

## 78. `CommandError` of a failed `$(…)`

A failed `$(…)`'s `CommandError` carries what the capture read: `.output` is the captured text (merged for `$(-e …)`, like `check_output(stderr=STDOUT)`); `$(-eO …)` gives `.stderr`; `.result` is the pipeline's `Result`.

Why: M7 gave `None`: the text was read, then dropped; `except CalledProcessError as e: print(e.output)` is the Python habit.

Refs: decision 51 (M7 review); `../../docs/language_tour.md`. By: an agent.

## 79. Completion markers

Shown in ptk's bottom toolbar until the text or the cursor changes.

Why: a lone marker in the menu was applied as a completion; the agent-tui harness draws no toolbar (no CPR answer), so it is checked in a terminal (`tests/e2e/README.md` scenario 11).

Refs: §13.7 (T7.9); `docs/interactive.md`. By: an agent.

## 80. xonsh's job printing (T7.5)

xonsh's job-dict line for a background start is suppressed by wrapping `xonsh.procs.jobs.print_one_job` during the start; "There are stopped jobs." on ^D is xoxo's own; running jobs do not stop ^D.

Why: making xonsh non-interactive for the start would skip process groups and the terminal hand-off; xonsh's `clean_jobs` needs `XSH.history`.

Refs: decision 66. By: an agent, from the spec or a review.

## 81. `$?` after the rc file

`<returncode=0>` at the first prompt, whatever the rc's last command did.

Why: the user's first `$?` is their own.

Refs: decision 65 (T7.1). By: an agent, from the spec or a review.

## 82. Not-found lookup

`xonsh.procs.executables.locate_executable` (a stat per `$PATH` entry), not the commands cache.

Why: what xonsh launches with, so the check and the launch cannot disagree; a stat per entry is small next to xonsh's 28 ms per command (§19).

Refs: decision 70 (T7.7). By: an agent, from the spec or a review.

## 83. Exit signals

SIGTERM and SIGHUP handlers replace xonsh's (`SystemExit(sig)`): they close the session and die of the signal (SIGHUP at the prompt hangs up the jobs first). SIGINT, SIGTSTP, SIGTTIN, SIGTTOU stay xonsh's.

Why: xonsh's left the temp dir behind; the caller still sees the signal.

Refs: §10.3 (T7.8). By: an agent, from the spec or a review.

## 84. Highlighting

Lexical only (scanner tokens; no runtime state, no parser); classes by mode and token kind; ANSI colour names, no backgrounds; `config.highlight`, `config.style`; an unknown command is not marked (§20). Colours: (a) keep the implementer's (interim; the PO, note 3 of 2026-11-18: fine on their themes); (b) bold or italic without colour for operators and comments.

Why: shows how a line is read (U or P) as it is typed, which is what lexical modes are for; ANSI names follow the terminal's theme.

Refs: §12.1 (M8); `docs/interactive.md`, `docs/config.md`. By: an agent; the colours: (a), PO 2026-11-18.

## 85. jedi without live objects

Interim: `jedi.Script` over the shadow source, free names declared from their importable types; no object of the session reaches jedi, and nothing is imported for completion, with no exception. One worker thread; a timeout gives a marker; `config.jedi` turns it off.

Why: jedi's `Interpreter` (tried in T8.3) still calls `__getattr__`/`__dir__` of user objects and reads live containers; P2 is a requirement.

Refs: §13.9, criterion P2 (M8); `docs/interactive.md`. By: the PO.

## 86. Smart case

A prefix with no uppercase letter also matches case-insensitively, as a second tier after the exact-case matches, for in-process kinds (commands, paths, env vars, Python names); carapace keeps its own matching, its file values case-insensitive through `CARAPACE_MATCH=1`.

Why: zsh's and fish's habit; a fixed rule keeps the set predictable. Without it `cat readme⇥` found nothing against the README.

Refs: §13.6, study P6 (M8); `docs/interactive.md`. By: an agent.

## 87. `type`

Nothing yet: `type` at a statement start is Python (decision 20), `$ type ls` is a command not found (xonsh has no `type`), and decision 73's hint points to `which`; the README uses `which`. Options: (a) as now; (b) a xoxo `type` command (bash's answer: alias, builtin or file); (c) SPEC §14's example becomes `$ which ls`.

Why: SPEC §14 shows `$ type ls`, which fails.

Refs: SPEC §2, §14 (M7 review). By: the PO.

## 88. Where jedi runs

Interim: jedi runs in a daemon thread of the shell's process, with `gc.freeze()` after its import and each warm-up shape. Options: (a) the thread alone; (b) a helper process (no GIL or collector shared with the prompt, a timed-out job can be killed; costs a process start, a pipe per request and its lifecycle); (c) the interim.

Why: measured: without the freezes a full collection holds the GIL 83–93 ms during the warm-up (3.12) and F2's p95 goes 24 → 108–140 ms; with them F2 is 20–23 ms. M9 does not depend on it.

Refs: §13.9, F6 (M8 review); `docs/interactive.md`. By: the PO.

## 89. Which modules jedi is told about

A module (or a class of one) is declared to jedi only when it and each loaded package above it have a file, extension, built-in or frozen loader, read from `__spec__`; any other loader (an import hook) gets the marker.

Why: jedi asks every finder of `sys.meta_path`; a loader without a file made it import the module and read live objects.

Refs: §13.9 (T8.5, M8 review). By: an agent, from the spec or a review.

## 90. Highlighting reads statements, not the buffer

`spans(text, result, start, end)` reads from the checkpoint before `start` to the one after `end`; the lexer keeps each window it read for the lines of the same statement (T9.0b).

Why: F8: the whole buffer's tokens cost 7 ms at 10 kB; per line, a 10 kB bracketed statement cost 171 ms per keystroke.

Refs: §12.1 (T8.2, M8 review). By: an agent, from the spec or a review.

## 91. Nested headers: which, and what may follow a colon

Every compound header's colon may be followed on its line by nothing, a comment, `;`-separated simple statements, or one compound statement (Coconut): `if while for with try def class match`, `async` forms, also after a clause's colon. Errors: a clause, `case` or decorator after a colon or `;`, a compound statement after `;`, anything after a `match` colon. `@ ` headers nest too.

Why: Coconut's grammar and Python's rules; each error was already Python's "invalid syntax".

Refs: S§2 One-line blocks (M9); `../../docs/language_tour.md`. By: the PO, 2026-11-22.

## 92. Clause binding after nested headers

A line of nested headers reads as each header after a colon on its own line at its column; Python's rules then bind a later clause to the header at its column (`if a: for f in fs: g(f)` ⏎ `else:` is the `if`'s, `      else:` the loop's). A clause at the column of no header that can take it is an error (A§8.1).

Why: The PO's note: P text over a newline follows Python's indentation norms. Python binds the clauses itself through the rewriting (decision 95).

Refs: S§2, S§10, S§15; `../../docs/language_tour.md`. By: the PO, 2026-11-22.

## 93. Ambiguous `else`

Answered by the PO (2026-11-19): on the same line, the innermost header that takes the clause (Coconut, option (a); decision 102); on the next line, the column (decision 92). The M9 interim (an error when the innermost acceptor was a loop or a `try` and an outer header took `else` too) is removed by T12.3.

Why: "`if …: for …: … else: …` → the `for`'s `else`; the same for `try:` and any other construct" (`notes`).

Refs: S§2 (M9); `../../docs/language_tour.md`. By: the PO.

## 94. Mode after a header colon

P, as on the next line, at every depth; the §7.3 rules apply at each statement start; after `;`, decision 53. (a), the PO's choice; the options were (b) U after a colon on a line whose own default is U, (c) U after every colon.

Why: Python and Coconut; S§2's "blocks are P". (b) is what a bash or xonsh user types first, but a body would change mode when moved to the next line and `if a: x |> f` would change meaning.

Refs: A§7.2; `../../docs/language_tour.md`. By: the PO, 2026-11-22.

## 95. Lowering of nested lines

Nested lines are rewritten to indented Python before `ast.parse`: a nest point becomes a newline and the spaces of its keyword's column; a clause line bound to a `@ ` header takes that header's indentation. Python parses the blocks, binds the clauses and reports indentation errors, mapped back to source lines. A tab-indented block under a nested header is a `TabError`.

Why: A§1 principle 2; with decision 103 (b) Python sees the user's columns, so its messages are about them.

Refs: A§8.1, A§9.2 (M9; columns T12.3, built). By: an agent, from the spec or a review.

## 96. jedi: the line's headers in the shadow

Interim: when the statement at the cursor follows header colons on its line, the shadow carries those headers as indented Python, so `for p in ps: p.na⇥` goes to jedi instead of "`p` is not defined". Options: (a) nothing; (b) the interim; (c) also the headers of earlier lines that enclose the cursor.

Why: the INTENT's own example (`with …: for …: print(line.st⇥`) gets candidates; a function of the text (P1), source only (P2).

Refs: A§13.9 (M9). By: an agent.

## 97. Enter away from the end; Alt+Enter, Shift+Enter

(a) and xonsh's other half, the PO's choice (2026-11-22): Enter runs a whole input (`COMPLETE` or `INVALID`) wherever the cursor is on its last line with text; with text on a line below the cursor it inserts a newline; an incomplete input is continued. Alt+Enter always runs the input, whatever its status and the cursor (xonsh's "execute block now"); Shift+Enter always inserts a newline (it was Alt+Enter's job). The option was (b) Enter runs also with text below the cursor.

Why: the PO: "do like xonsh, including Alt+Enter always submits"; xonsh and IPython.

Refs: A§12 "Continuation" (M11, the PO's note 2; T17.2); `docs/interactive.md`, `docs/keys.md`. By: the PO, 2026-11-22.

## 98. Keys of the suggestion and the history

xonsh's keys: Alt+Right and Ctrl+Right take a word of the grey suggestion and move a word without one; Up and Down with text before the cursor walk the entries that start with it. Right, Ctrl+F, Ctrl+E and Alt+F stay ptk's; Tab stays completion. Options: (a) the interim; (b) Up as before (decision 5) and only the word keys.

Why: the PO looked for these keys, xonsh's habits; both are ptk features (decision 5 asks for nothing beyond ptk's own).

Refs: decision 5 (M11, the PO's note 4); `docs/interactive.md`, `docs/keys.md`. By: an agent.

## 99. Where the runtime names live

`from xoxo import CommandError, Result, Job` (lazy); they are not bound in the session's namespace. Options: (a) the interim (import what you name); (b) also bound in every session, as xonsh links `XonshCalledProcessError` into `builtins`.

Why: S§13 names them, but no session could (`except CommandError` was a `NameError`); `subprocess.CalledProcessError` keeps working (decision 51).

Refs: S§13, decision 51 (M11); `../../docs/language_tour.md`. By: an agent.

## 100. `source FILE`

The file runs as a script in the session's namespace (decision 18: a failed command stops it; its status is `source`'s); `source FILE ARGS…` sets `sys.argv` meanwhile (replaced by decision 118: no arguments); `source` alone: status 2; `exit` in the file ends the shell. A syntax error in a file not named `.xo` hints at `source-bash` and `source-xonsh`. Not covered: `source` in a capture or a pipeline.

Why: bash's behaviour where it has one; `.venv/bin/activate` is the file most `source`d by hand, and `source-bash` runs it.

Refs: S§13, decision 56 (M11); `../../docs/language_tour.md`. By: an agent.

## 101. Tab after a directory whose name needs quoting

Interim: a quote that the insertion opened is closed after a directory or a `nospace` value, with no space (`cd my⇥` → `cd 'my dir/'`); a quote the user typed stays open (`cd 'my⇥` → `cd 'my dir/`). Options: (a) the interim; (b) backslashes for a name whose only specials are blanks (`my\ dir/`); (c) the quote left open.

Why: With the quote open the input was incomplete, so Enter went to a new line inside the string (`cd my⇥⏎` failed). The next Tab still continues.

Refs: A§13.6, completion study P7 (M11 review); `docs/interactive.md`. By: an agent.

## 102. A clause on the same line

A clause (`elif`, `except`, `finally`, `else` followed by `:`) after a simple statement of a line with a header colon before it belongs to the innermost header of the line that accepts it: `if a: if b: x() else: y()` is `if b`'s, `if a: for f in fs: g(f) else: y()` the loop's. None accepts: an error. Not after a U statement (decision 105).

Why: The PO's choice (2026-11-19) and note 1's first example; Coconut. `else` needs its colon so that `x if c else y` keeps its meaning.

Refs: S§2 (T12.1; T12.2–T12.3, built); `../../docs/language_tour.md`. By: the PO; the details by an agent.

## 103. The block after a line of nested headers

(b), the PO's choice (2026-11-22): the block of a line that ends with a header colon is indented past the column of its innermost header's keyword, by any width, as in Python (`with open(p) as fh: for line in fh:` ⏎ 21 spaces or more). The option was (a) past the line (M9's rule, Coconut: four spaces), where a clause at the line's column climbs from the innermost header and a statement in an outer block after the inner one is not writable; T12.3b is dropped.

Why: Python's norm, which Python checks through the rewriting. (b) refuses exactly what (a) accepts, so (a) later changes no working program (principle 5). Cost of (b): four-space blocks move right.

Refs: S§2, S§10 (T12.1; T12.3, T12.4 built); `../../docs/language_tour.md`. By: the PO, 2026-11-22.

## 104. `@ ` and columns

A header's column is its keyword's, after `@ ` and its blanks, and so is a clause's: `@ if a: x()` ⏎ `  else: y()` is the `if`'s `else`, `else:` at column 0 there an error; also over several lines.

Why: The note's second and third examples; one rule for nested headers and `@ ` ones.

Refs: S§2 (T12.1; T12.3, built); `../../docs/language_tour.md`. By: the PO, 2026-11-22.

## 105. Python words in a nested command

An unquoted word that Python could read as the rest of its line (`and`, `or`, `not`, `in`, `is`, `if`, `else`, `elif`, `except`, `except*`, `finally`, `as`: operators, the conditional, `with … as`, clause words; not other keywords, so `if a: $ type ls` and `$ echo pass` run) at the start of a word of a `$ ` command that follows Python code on its line (after a header colon, in a header, as an operand: `if a: $ rm x else: …`, `if $ echo and True:`, `return $ …`) is an error: "`and` cannot be used unquoted in a `$ ` command that follows Python code on its line", hint: quote it or write the command as `![…]` (a clause word: also the next line). The word's unquoted literal start is compared, so `and`, `and$(…)`, `and"x"` are refused and `android`, `-and`, `"and"` pass. Built (T12.2: the clause words after a header colon; T17.1: the whole list, in a header and as an operand).

Why: Safety: `if a: $ rm -rf build else: …` would pass `else:` to `rm`, and `if $ echo and True:` runs `echo and True`. Not after `;` (the Python before it is closed). Not a `\b` match on the text: `find -and`, `-not`, `-or`.

Refs: S§2, S§7 (T12.1; T12.2 and T17.1 built; widened by the PO 2026-11-22); `../../docs/language_tour.md`. By: the PO, 2026-11-22.

## 106. Command hooks and atuin

`config.before_command` / `config.after_command` run around each input, in the REPL only; `config.atuin = True` (off by default) records each input in atuin and binds ^R to `atuin search`; Up stays xoxo's (decision 98). Options: (a) the interim; (b) also atuin's Up binding; (c) on by default when `atuin` is on `$PATH`.

Why: atuin's own integrations do this; hooks let the rc file do the same for other tools; off by default because it writes to the user's atuin database and changes ^R.

Refs: A§12.2 (M13, the PO's priority "hooks atuin"); `docs/interactive.md`, `docs/keys.md`, `docs/config.md`. By: an agent; replaced by 120 (PO, 2026-11-22): `config.atuin` and `shell.atuin` are gone.

## 107. The differences from xonsh as data

`../docs/differences_from_xonsh.toml` is the source; `tools/gen_docs.py` writes `docs/differences_from_xonsh.g.md` (by domain, readable on GitHub) and `../docs/differences_from_xonsh.g.html` (by domain or by reason, with filters); a test keeps them in step. Reasons: intent, robustness, bash, python, runtime, simplicity.

Why: the PO asked to sort by domain and by reason; one source, two views; the page carries the data, so it opens as a file.

Refs: A§16.1 (M13, the PO's note). By: an agent.

## 108. `docs/` and its tags

Five small Markdown pages (index, language, interactive, keys, config) plus the xonsh pages; every section tagged `[PO]`, `[PO-via-agent]`, `[agent]` or `[open]`; `gen_docs.py --pending` lists what waits for the PO; the README keeps the pitch, an example, install and pointers; STATUS ≤ 30 lines. Minor decisions stay only in §17, unconfirmed.

Why: the PO: "each aspect can be tagged … so that i can approve or amend it", "STATUS should be *much* simpler".

Refs: A§16.1 (M13, the PO's note). By: an agent.

## 109. Brace expansion

Bash's rules as `bracex` implements them (S§5.3); the PO accepts its differences from bash. Beyond bash: (b) a brace expansion in command position is an error; (c) so is one as a redirection target (bash: "ambiguous redirect" at run time); (d) in a brace word, a glob with no match is passed as typed, as bash and xonsh do, even when no alternative matches (superseded by decision 116: dropped, unless `failglob` is off); (e) more than 1000 words is an error.

Why: bash habits (`cp f{,.bak}`); a maintained library instead of ~170 lines of parser; (b), (c) follow error-over-surprise (principle 5, decision 32); (d) is the bash and xonsh habit for `*.{py,md}`.

Refs: S§5.1, S§5.3 (2026-11-20, the PO's request; `bracex` chosen by the PO the same day); `../../docs/language_tour.md`. By: the PO, 2026-11-20: (b), (c), (e) and the rest confirmed; (d) confirmed by T15.3, which replaced the "did you mean" hint of T15.2, then superseded by decision 116.

## 110. `~name` of an unknown user

An error: "`~name`: no such user (quote or escape the `~` to keep it)". Only for a `~name` that starts a word and has the shape of a user name; after an `=` it stays text (xonsh's superset rule), and bash's `~-`, `~+`, `~N` stay literal (not a user name).

Why: The other unset or unmatched things (`$UNSET`, a glob) are errors; a typo in a user name is the same mistake.

Refs: S§5.1, OSH `strict_tilde` (T15.4, the PO, 2026-11-20); `../../docs/language_tour.md`. By: the PO; the two exceptions by an agent.

## 111. `$((`

A scanner error with the hint `@(n + 1)` and `$( (…) )`, in a word and in `"…"`. T15.0b (the not-found hint for `$(( 1 + 2 ))`) is dropped: the error comes before anything runs.

Why: `$(L)` is a subshell already, so `$((cd d && ls))` equals `$(cd d && ls)` and a group right inside costs a blank; the rule is two characters, not a guess at a command name.

Refs: S§5.1, OSH `$((` is always arithmetic (T15.4, the PO, 2026-11-20); `../../docs/language_tour.md`. By: the PO.

## 112. A source that is not UTF-8

`xoxo FILE`, `source FILE`, the rc file and standard input: one line `xoxo: NAME: line N: not valid UTF-8 (byte 0xNN)` and no run; status 2 for `xoxo FILE` and standard input, 1 for `source`, the rc file skipped.

Why: It was a Python traceback from inside xoxo.

Refs: S§10, OSH `strict_parse_utf8` (T15.4, the PO, 2026-11-20). By: the PO.

## 113. Extended globs

Not supported (`@(` is Python); the NameError of `*.@(py|md)` gets a `hint:` line (A§11).

Why: The error was a bare `NameError`; a bash user typing an extglob learns nothing from it.

Refs: S§6.4, OSH extglob (T15.4, the PO, 2026-11-20); A§11. By: the PO.

## 114. `command`

`command [--] NAME ARGS…`, `command -v`, `command -V` as A§10.6 says; `-p` and other options status 2. A builtin is an alias that is a function when the backend starts; a user alias added later, and xonsh's string aliases, are skipped. Interim: a user who redefines a builtin's name gets their version from `command NAME`.

Why: A shell with aliases needs a way to run what an alias hides; `command -v NAME` is the usual probe in scripts. xoxo already replaces xonsh's `jobs`, `fg`, `bg`, `source` and wraps `cd` the same way (decisions 56, 74, 75).

Refs: S§13 (T15.4, the PO, 2026-11-20); A§10.6; `../../docs/language_tour.md`, `../docs/differences_from_xonsh.toml`. By: the PO; the interim by an agent.

## 115. Where the builtins live

Two places, by the layer a builtin needs. The ones written over the interpreter (compiler, `config`, the session: `alias`, `unalias`, `help`, `set`, `shopt`, `source`, `source-xoxo`) are the package `interpreter.builtins`, which `interpreter.startup` alone imports to register them (`define_builtin`, `define_source`). The ones written over xonsh's tables (`cd`, `jobs`, `fg`, `bg`, `command`) are `runtime.xonsh_builtins`, with their pure rules in `runtime.jobs`, `runtime.command_builtin` and `runtime.ancestor_path`.

Why: only `runtime.xonsh_*` may import xonsh, `runtime` may not import `interpreter`, and `completion` reads `runtime.ancestor_path`. By: the PO (T15.5, 2026-11-20; T36.7, 2026-12-08).

## 116. A glob with no match

`config.failglob`, `True` by default (bash's `failglob`): an error; in a word with braces a glob with no match is dropped, and the word fails only when none of its globs matches (quoted and glob-free alternatives do not count). `False`: passed as typed, as in bash and xonsh. The runtime reads the option through `Session.options` (an `Options` protocol, `DefaultOptions` outside the shell); `start_session` sets it to `xoxo.config.config`, read at each expansion, so a script can switch it on.

Why: Error over surprise (principle 5), with bash's behaviour one setting away; the PO first chose bash's default, then the error (2026-11-21). Dropping in brace words keeps `*.{py,md}` usable, as zsh does not. `Session.options` keeps `runtime` from importing `xoxo.config` (A§5.2).

Refs: S§5.3, decision 109 (d) (T15.6, the PO, 2026-11-20/21); `../../docs/language_tour.md`, `docs/config.md`, `../docs/differences_from_xonsh.toml`. By: the PO.

## 117. `shopt`

**"No `set -o`" superseded by decision 160.**

`shopt` over the boolean fields of `config` (`shell.shopt`, given to the backend by `start_session` through `Backend.define_builtin`): bash's `-s`, `-u`, `-q`, `-p`, words and statuses; no `set -o` (its options will be `shopt` names). `highlight` is live for it (T18.1: no field is start-only any more; `atuin` went with decision 120).

Why: A shortcut for `from xoxo.config import config; config.X = …` at the prompt; bash's name.

Refs: S§13 (T15.7, the PO, 2026-11-21); A§10.5; `docs/config.md`, `docs/differences_from_bash.md`, `../docs/differences_from_xonsh.toml`. By: the PO, 2026-11-21.

## 118. `source` picks the language

`source FILE` runs FILE as the language of its extension (`.xo` xoxo; `.xsh`, `.py`, `.xonshrc` xonsh; `.bash` and bash's dot files bash; `.zsh` and zsh's zsh), else of its `#!` line (xoxo, xonsh, python → xonsh, bash and osh → bash, zsh, sh/dash/ash → sh); `.sh` and `.profile` without one sh, any other file xoxo with the hint after a syntax error. Foreign files go to `source-xonsh -e` (xonsh's `source`; `-e`: any extension), `source-bash`, `source-zsh`, `source-sh` with `--show-output` (xonsh drops what the file prints otherwise); `source FILE…` takes several files, which must exist and share one language (else nothing runs); no `source*` command takes arguments for the files (replaces decision 100's ARGS). `source-xoxo FILE…` runs xoxo files in order until one fails; `source-xonsh` and the other `source*` of xonsh are xonsh's, untouched.

Why: The PO: `source` should run what it is given; xoxo when nothing says otherwise. xonsh's commands have no working arguments (`source-foreign` reads more files, xonsh's `source` gives `$ARGS` until a name is a file), so neither has xoxo's. The dot-file names, `.py`, `.profile` and the python `#!` are the agent's.

Refs: S§13, decisions 56, 100 (the PO, 2026-11-21); A§12; `../../docs/language_tour.md`, `docs/config.md`, `docs/differences_from_bash.md`, `../docs/differences_from_xonsh.toml`. By: the PO; the details by an agent.

## 119. `@.`, the session object

xonsh's spelling `@.` is kept, but xoxo's own object stands behind it, not xonsh's `XSH`: `@.env` (a view of `Backend.env`: `[]`, `get`, `in`, `swap(**kw)` as a context manager that restores the previous values, `help(name)` from `Backend.env_doc`), `@.imp` (inline import: `@.imp.json.dumps`, `@.imp.os.path`), `@.lastcmd` (the last `Result`, as `$?`). Any other attribute is an `AttributeError` whose message names the three and, for xonsh's own (`ctx`, `shell`, `execer`, `history`, `aliases`, …), says it is not supported. `@.` is read only where a Python operand starts (after an operand `@` stays matmul: `a @.5`); a statement starting with `@.` is P; a decorator may be `@@.imp.m.f(…)`. In U words `@` stays literal except in `@(`. `__xonsh__` in builtins stays an undocumented leak. Built in T16.1: `runtime.at_session` (§10.7), bound as `__xoxo_at__`; `Tok.SESSION` and a `Session` piece (§7.4, §9.2); `swap` takes keywords only. M16 review: the deviations accepted (§10.7); `match @.…` (T17.0a) and the `@.imp` proxy seen as its module (T17.0b) planned.

Why: The PO's xonsh rc uses `@.env[…]`, `@.imp.…` and `@@.imp.….f(…)`: same spelling, nothing new to learn. Exposing `XSH` would make xonsh's internals xoxo's API (principle 3), let `@.ctx.clear()` remove `__xoxo__` (the `xreset` row), and give xonsh objects where xoxo has its own (`@.lastcmd`).

Refs: S§2, S§6; `notes/2026-11-17_xonsh-alignment.md` §5 option (c) (the PO, 2026-11-21); A§1 principle 3; `../docs/differences_from_xonsh.toml`. By: the PO, 2026-11-21; the details (the proxy, `swap` by keywords) by an agent.

## 120. The REPL fires xonsh's events; atuin by its own script

The interactive REPL fires `on_precommand`, `on_postcommand` and `on_ptk_create` as xonsh does and no other event of xonsh's shell (xonsh's runtime still fires its own, such as `on_chdir`: M18 review); atuin is loaded from the rc file by `XSH.builtins.execx($(atuin init xonsh --disable-up-arrow))`. `config.atuin`, `shell.atuin` and `shopt`'s start-only rule are removed; `config.before_command` and `config.after_command` stay as the plain Python way. Options: (a) a `xoxo.contrib.atuin` module enabled from rc, (b) a snippet in `../../src/xoxo/data/rc.xo`.

Why: atuin ships every shell's integration, the hooks are the same as xonsh's, and other tools' xonsh scripts may work too.

Refs: A§12.2 (T18.1, the PO, 2026-11-22); `docs/interactive.md`, `../docs/differences_from_xonsh.toml`. By: the PO, 2026-11-22.

## 121. `shell` is split into `interpreter` and `repl`

`xoxo.shell` becomes `xoxo.interpreter` (build a session, run source: scripts, `-c`, stdin, rc, `source`, `shopt`, `--complete`, `--dump`, errors) and `xoxo.repl` (`loop`, `keys`, `lexer`, `prompt`, `hooks`, `completer`). `completion.ptk` is merged into `repl.completer`, so `completion` no longer imports prompt_toolkit. `interpreter` never imports `repl`; prompt_toolkit only in `repl` and `interpreter.colors`. `runtime` stays top level, and there is no `language` package over `syntax`, `compiler` and `completion`. Rejected names: `repl` for the whole package, `session`, `interp`. Older rows keep the names they had then.

Why: The word "shell" meant too many things; scripts do not need the REPL; the language server of M20 imports `syntax`, `compiler` and `completion`, never `interpreter` or `repl`. Oils makes the same cut (`core/shell.py`, `core/comp_ui.py`).

Refs: A§5, A§12 (T19.1, the PO, 2026-11-22). By: the PO.

## 122. The pre-commit hook runs the locked tools

`.pre-commit-config.yaml` runs ruff, ruff format and mypy as `repo: local` hooks (`language: system`, `entry: uv run --frozen …`; mypy with `pass_filenames: false`, so it checks `src` from `[tool.mypy] files`), not the pinned `ruff-pre-commit` v0.8.6 and `mirrors-mypy` v1.14.1 mirrors. The `pre-commit-hooks` repo (trailing whitespace, yaml, toml, merge conflicts, debug statements, large files) stays. `git commit --no-verify` is not used.

Why: The mirrors were pinned at T1.1 and never moved, while `uv.lock` has ruff 0.17.4 and mypy 2.4.1; the old mypy ran without xonsh, jedi or the `[tool.mypy]` overrides, so the hook and CI disagreed on code no task touched. One version of each tool, the one CI and agents run. Cheap to undo: put the mirrors back with current `rev`s and `additional_dependencies`.

Refs: A§16 (T19.1 stop, arbiter, 2026-11-22). By: an agent.

## 123. Editors through one language server

Editor support is the language server `xoxo-lsp` (pygls, stdio) and nothing else for now: no editor plugin, no TextMate grammar, no tree-sitter grammar (A§20 keeps the last for editors without LSP). JetBrains IDEs through LSP4IJ's user-defined server. Same repository and distribution: `src/xoxo/lsp/`; pygls only in `xoxo.lsp`. Built at first with an extra `lsp`; the PO made pygls a normal dependency on 2026-11-22 (ad0fce1): `uv tool install xoxo` brings `xoxo-lsp`. Layers: `syntax`, `compiler`, `completion`, `runtime.types`, `runtime.at_session`, `config`; never `interpreter`, `repl`, the rest of `runtime`, xonsh or prompt_toolkit; nothing imports `xoxo.lsp`; no user code runs (P2). Semantic tokens on by default. xonsh-language-server (MIT) is read, not copied (A§21).

Why: The server's colours and errors are the scanner's and the compiler's, with no second grammar; JetBrains IDEs do not use tree-sitter for third-party languages, and LSP4IJ needs no plugin; the same server serves VS Code, Neovim and Helix. A separate repository would freeze internal modules that change every milestone into a versioned API, while the server must read the installed xoxo's language. xonsh-language-server has semantic tokens off because a grammar colours the file; here they are the only colouring.

Refs: A§21, A§20 (T20.1, the PO, 2026-11-22). By: the PO.

## 124. M20's server features

`initialize`; incremental sync; `semanticTokens/full` (no `range`, no `delta`); pushed diagnostics; completion. Later (A§20): hover, definition and references through jedi on a whole-file shadow (decision 96 (c)), document symbols, signature help, tokens `range`, pull diagnostics. Options: (b) hover and definition now; (c) document symbols now.

Why: The five reuse built code; LSP4IJ asks only `full`; hover and definition need a whole-file shadow, a design of its own with P2's questions.

Refs: A§21, A§20 (T20.1). By: an agent; the PO took it off STATUS.md on 2026-11-22 (b20d53c): taken as confirmed.

## 125. The semantic token legend

Each `syntax.highlight` class gets a standard LSP type: commands and builtins `function` (builtins with `defaultLibrary`), keywords and sigils `keyword`, forms `macro`, strings `string`, escapes `regexp`, numbers `number`, variables and `NAME=` `property`, operators, redirections and pipes `operator`, comments `comment`; arguments, Python names and errors no token. Option (b), a legend of xoxo's own names with a colour page, needs an IDE plugin or extension (decision 123).

Why: Standard types get the default themes' colours in IntelliJ (LSP4IJ's table), VS Code and Neovim. `variable` would be IntelliJ's underlined reassigned local; `regexp` is the type LSP4IJ draws as a string escape. `True`/`False`/`None` are `p.builtin` in the REPL too.

Refs: A§21, A§12.1 (T20.1). By: an agent (the colours); the PO took it off STATUS.md on 2026-11-22 (b20d53c): taken as confirmed.

## 126. Diagnostics in the editor

The scanner's diagnostics at each change; the compile check (`compiler.check`: parse, lower, `compile()`, never exec, with `explain`'s hints, no `linecache` entry) in a thread at once on open and save and 0.25 s after the last change, published only for the current version; all scanner errors and at most the first compile error (a `didChange` keeps the last compile error in its at-once list while it ends before the edit, T21.0b); severity Error, source `xoxo`, the hint on the message's second line. Options: (b) compile on save only; (c) compile on the loop at each change.

Why: What `xoxo FILE` reports, when it can be known; a 10 kB compile takes 72 ms, too slow per keystroke on the loop.

Refs: A§21, A§11 (T20.1). By: an agent, from the spec or a review.

## 127. `Sources` without a session

`EditorSources`: commands from the server's `$PATH` plus the 33 aliases of a session without rc (`SESSION_COMMANDS`, pinned by a test); the environment is the server's `os.environ` (the IDE's); `env_is_sequence` by xonsh's `PATH`/`DIRS` patterns; an empty namespace; `cwd` the workspace folder of the document, else its directory; users, carapace and jedi as in the REPL; `initializationOptions` `carapace` and `jedi`. Options for the environment: none; a login shell's `env` (runs the profile: no). For `cwd`: the document's directory first.

Why: A session would run the rc file and import xonsh (P2, decision 123). The IDE's environment is the nearest without running code; carapace runs completers, not the document's code, as in the REPL.

Refs: A§21, A§13.2 (T20.1). By: an agent (the IDE's environment and directory, carapace on); the PO took it off STATUS.md on 2026-11-22 (b20d53c): taken as confirmed.

## 128. LSP positions

Offsets inside; `lsp.positions` (stdlib) converts at the boundary from `SourceFile`'s lines (split at `\n` only), in the encoding pygls negotiates (the client's first of utf-8, utf-16, utf-32; utf-16 by default and LSP4IJ's only one); token lengths in the same units; past a line's end clamps. pygls's `offset_at_position` is not used.

Why: pygls's lines come from `str.splitlines`, which also breaks at a form feed and six other characters xoxo keeps in a line. `syntax` stays free of LSP.

Refs: A§21 (T20.1). By: an agent, from the spec or a review.

## 129. Which files the server reads

Every document the client sends is read as a xoxo file (default U, `@@` as in a script, `interactive=False`), whatever its language id or name. Clients: language id `xoxo`, the pattern `*.xo` (`rc.xo` included); a script without an extension by its name (LSP4IJ), its shebang (Helix `shebangs`, Neovim `vim.filetype.add`).

Why: In LSP the client picks the documents; LSP4IJ maps by name, not content.

Refs: A§21; `../../docs/xoxo-lsp.md` (T20.1). By: an agent, from the spec or a review.

## 130. The server's threads and budgets

pygls's loop does the sync, the scan, the scanner's diagnostics and the tokens; the compile check and completion run in its thread pool (one completion at a time; a stale one answers empty and incomplete); jedi in its worker; the warm-up in `xoxo-lsp-warm` after `initialized`. Budgets: L1 tokens of 10 kB after an edit ≤ 20 ms p95, L1b from scratch ≤ 40 ms p95, L2 in-process completion in a 10 kB document ≤ 30 ms p95 (F2).

Why: Measured at T20.1: scan and spans 8.8 ms after an edit (20 ms from scratch), encoding 2.5 ms; jedi may wait 2 s and cannot run on the loop.

Refs: A§21, A§13.8 (T20.1). By: an agent, from the spec or a review.

## 131. The server's tests and the dev install

Logic in plain functions tested by tables (`tests/lsp/`), the server over stdio with pygls's `LanguageClient` under `asyncio.run` (`tests/e2e/test_lsp.py`), a subprocess row on what is loaded; the `dev` group listed `xoxo[lsp]` until the PO made pygls a normal dependency (2026-11-22), which installs it everywhere. Options: pytest-lsp (with pytest-asyncio); handlers on mocked servers.

Why: No new test dependency or async style; `uv sync`, CI and the 3.13 venv always install the server.

Refs: A§21, A§15, A§16 (T20.1). By: an agent, from the spec or a review.

## 132. `../../docs/xoxo-lsp.md`

(The PO, 2026-11-22: `docs/xoxo-lsp.md` for the server, `docs/editors/` one page per editor.) One page, `[agent]` per section: install, LSP4IJ (command, `*.xo` mapping, language id, colour page, the legend), VS Code (needs an extension; none shipped), Neovim and Helix snippets, what the server does not know; one row of `docs/differences_from_xonsh.toml`.

Why: Where a user looks; the PO approves by tag (decision 108).

Refs: A§16.1, A§21 (T20.1). By: an agent, from the spec or a review.

## 133. L1/L1b test thresholds

The budgets stay (L1 ≤ 20 ms p95, L1b ≤ 40 ms p95). `tests/lsp/test_lsp_perf.py` asserts the project's thresholds, three times the budgets (60 ms and 120 ms), as every other perf file does (F2: 90 ms for 30 ms), and prints median and p95; A§13.8 records the measured numbers, a near miss included. Options: raise the budgets to about 3× the medians (35/70 ms); make `spans` incremental first; assert a median or p90.

Why: T20.3 item 5 already asked for "the project's 3× thresholds"; the stop came from thresholds written equal to the budgets. Measured at T20.3 on a loaded desktop: L1 median 11–13 ms (spans 8 ms, encoding 2.2 ms, cached scan 0.1 ms), p95 about 18 ms alone, 24–30 ms in pytest; L1b median 23–26 ms, p95 36–50 ms. Both well under an editor's interactive limit; keeping the budget makes a slip visible in A§13.8 without a flaky row. A faster `spans` is a highlighter task (A§20) if an IDE shows lag.

Refs: A§13.8 (T20.3). By: an agent.

## 134. `![A; B]`, `{ L }`, `${ L }`, matched brackets

`![…]` holds lists separated by `;` or newlines, as `$(…)` does: they run in turn, a capture covers them all, the value is the last one's `Result` (`O.result(*thunks)`). `!(…)` stays one pipeline (decision 8: the PO kept the error). **Brackets match in U** (the PO, after comparing with xonsh, whose lexer matches every bracket kind on one stack): every `(` `)` `[` `]` `{` `}` not quoted, escaped, in a comment, in a `${NAME:-default}` or in a glob class matches one of its kind, nested properly, within its command (open at `;`, `|`, `&&`, `||` or a form's closer: an error at the opener; a closer that matches nothing: an error); a newline inside an open bracket continues the line (the PO). `UListFrame.brackets` is the stack (it replaces the `square` counter of `![`); `ScanState.closes_form` says when a `]` ends `![` and a `}` ends `{ L }` or `${ L }`: the frame's stack is empty, whatever touches the closer. A glob class (fnmatch's reading, `[]a]` included) escapes its content (the PO: a glob cannot be quoted); one that starts with `]` where a `]` could also end something is an error with the hint `![{ … }]` (the PO; `$[…]` will come). No rule of its own for command names (the PO): `{}` is a command, a lone `}` is an unmatched closer. A comment that ends a continued line is dropped by the parser (`ls | # c`, which was refused). `{ L }`: `Group(subshell=False)`, `O.block`, opened by a `{` word followed by whitespace at command position; `exit` inside is not caught. `${ L }`: `Capture(subshell=False)`, `O.capture(…, subshell=False)`, in words, in `"…"` and in P; the word goes on after its `}`. No capture flags on `${`. Both share `Tok.CLOSE` (`BRACE_OPENERS` in `DELIMITED_OPENERS`; `UListFrame.paren_closed` says which lists a `)` closes).

Why: Unmatched brackets in words are near nonexistent in practice (`tr { [`, `sed s/{/x/`: escape them); every common use is matched (`{}`, `HEAD@{1}`, `[ -f x ]`, `*.[ch]`, `{{ .X }}`). The scan costs about 2 % more on text without brackets (a second `_BARE` regex, `_PLAIN`, keeps the common path to one match), 14 % on text where every line has four bracketed words. `{ L } | c`, `! { L }`, `{ L } &` are refused as for `( L )`; in a block a statement starting with `{` is Python (`$ { … }`).

Refs: S§4.1, S§4.4, S§5.1, A§7.5, A§8 (2026-11-22, the PO). By: an agent, from the spec or a review.

## 135. String aliases are xoxo U

A string alias holds what `![…]` holds, is compiled when set (errors raised by the assignment, location `<alias NAME>`), and its Python runs in the session's namespace. Three kinds by shape: a **command** replaces the command (alias words, then the user's; alias redirections and env first), a **pipeline** is spliced into the user's pipeline (user words and redirections on its last command, user env on each), a **list** runs as a group `{ L }` in the current context when it is the whole pipeline, with the user's words after its last command, redirections and stdin on the group, env for its duration. Arguments always appended; no `$args`. After a replacement the first word is looked up again, except names already expanded; a running body's own name is no alias inside it; 100 expansions is an error. List aliases are resolved by xoxo too, their words literal. xoxo's `Aliases` subclass is xonsh's table; `Ops` resolves text aliases before the backend, which passes a left-over name as not an alias. Interim: a list alias as a stage of a pipeline, in `!(…)` or with `&` is an error ("a whole pipeline, like a group"; options: bash's textual reading; xonsh's thread).

Why: Bash's textual meaning where it is clear (command, pipeline), xoxo's group rule where it is not; one table, so `source-xonsh`, `source-bash` and `aliases[…]` agree; xonsh's `expand_path` would expand a list's `$NAME` twice (rule 4). A thread for a list alias in a pipeline sends its commands' output to the terminal (probe).

Refs: S§13.1, A§10.8, A§10.1 (2026-11-22, the PO: "string aliases are interpreted as xoxo U"; designed in `notes/2026-11-22_aliases-globs-design.md` Q1; T21.3, T21.4). By: an agent; the error for a list alias in a pipeline; literal list words; the session's namespace.

## 136. `alias` and `unalias`

xoxo builtins through `define_builtin`: `alias NAME=TEXT…` (each is `aliases[NAME] = TEXT`; a bad text prints its error, status 1, the rest still done; a bad name "invalid alias name"), `alias`/`alias -p` (every non-builtin alias, sorted, `alias NAME='TEXT'`, a list in `shlex.join`, a function as a `# NAME: a Python function` line), `alias NAME…` (`not found`: status 1), `unalias NAME…` (a builtin refused, status 1); `unalias -a` and other options status 2. A trailing blank in the text means nothing (superseded by 159). The not-found hint for `alias` goes; `SESSION_COMMANDS` gains both.

Why: bash's words and statuses; `-a` would delete `cd` and the other builtins, which live in the same table. `unalias` was not asked for; it is one function and alias files use it.

Refs: S§13.1, A§10.8 (2026-11-22, the PO: "`alias foo=...`", so that `source-xoxo aliases.sh` works; Q2; T21.5). By: an agent, from the spec or a review.

## 137. Function aliases

xonsh's protocol (`aliases[k] = f`, `@aliases.register`; parameters and return values as xonsh's). When the command is the whole pipeline of `run`/`feed`, xoxo calls the function on the main thread as a group: destination, terminal and nested commands as in `{ L }`; `stdout`/`stderr` are `sys.stdout`/`sys.stderr`, `stdin` is `sys.stdin` only when redirected, `spec` and `stack` None; exceptions propagate (S§9.1). As a stage of a pipeline, `&` or `!(…)`: xonsh's thread, its exception reported by xoxo (status 1, or the `CommandError`'s), and the commands it starts get the stage's streams as `/dev/fd/N` redirections (T36.5). Only a user's `FuncAlias`; builtins and other callables stay xonsh's.

Options: xonsh's mechanism as is: its commands follow the stage only when xonsh's threadable predictor says so (not for a program named by its path, `less`, …), and read the process's stdin. Why: `mise doctor | head` printed everything (T36.5); alone on the main thread, `f` behaves like `f(args)`. By: an agent (T21.6; T36.5).

## 138. Globbing through wcmatch

`wcmatch.glob.glob` replaces `glob.glob` (imported on the first glob; `wcmatch>=13,<14`, `bracex>=3.2.3`), with `GLOBSTAR` and three new `config` fields that `shopt` sees: `globfollow = True` (`FOLLOW`: `**` descends into links to directories, today's behaviour; bash ≥ 4.3 does not), `dotglob = False`, `nocaseglob = False` (bash's). Glob classes are read as bash and wcmatch read them, by the scanner too: `[^…]` negates, `[:alpha:]` and the 13 other POSIX names are members, `/` is no member. `bracex` and xoxo's tilde stay: braces expand on the source parts and in words with no glob, tilde after `=` with the unknown-user error, which wcmatch's `BRACE` and `GLOBTILDE` do not do. Options: translate `[^…]` and POSIX classes for `fnmatch`; an error with a hint for both.

Why: Probed: equal to the stdlib on every other row, equal to bash on the classes; 13–16 ms of import once, tens of µs per glob (execution speed is not a budget).

Refs: S§5.1, S§5.3, A§7.5, A§10.2 (2026-11-22, the PO: "`from wcmatch import glob` would help"; Q4; T21.2). By: an agent; the names, `globfollow` on.

## 139. Extended globs

None (decision 113 stays); T21.8 is not built; no `config.extglob`. An option cannot switch a syntax on (rule 1: the scan never depends on run-time state), and `@(` is always Python. Options: (b) `?(…)`, `*(…)`, `+(…)`, `!(…)` in a word always extended globs (today errors), no `@(…)`, no option; (c) (b) plus an option that only decides whether they fail at run time.

Why: (b) costs a scanner frame, highlighting and completion inside, and the Job error of `!(` at a word's start; without `@(…)` it is half of bash's.

Refs: S§6.4, decision 113 (2026-11-22, the PO: "extglob option to expose to the user, off by default"; Q5; confirmed by the PO 2026-11-23: "ok"). By: the PO.

## 140. `)` inside `![`

A `)` that does not close the top U list is an error at the `)` when the form owning the list is `![` (hint "`![…]` ends at `]`"), as it is for `{ L }`/`${ L }`; it goes to a frame below only otherwise. `f(![a )])`, also with a pipeline or a list inside, says "unexpected `)`" at the `)`.

Why: The error pointed at the `]`, after the form had silently ended.

Refs: A§7.5 (2026-11-22, the PO: "ok"; Q6; T21.1). By: the PO.

## 141. The `[provisional]` tag

`provisional` is a fifth tag, in `tools/gen_docs.py`'s `TAGS` (one vocabulary for pages and the TOML; `tests/test_docs.py` reads it): "the PO's choice for now, which they may revisit". It is not in `PENDING_TAGS`, so `--pending` no longer lists `xontrib`. The page's text stays the PO's. Options: (b) change the heading back to `[open]` or to `[agent]`; (c) commit with the row red; a page-only tag that the TOML does not accept.

Why: The PO chose the word and dropped the proposal, so the item no longer waits for them; reverting their wording is not an agent's call, and a red suite blocks every later commit. One line in `TAGS` and one in `../../docs/index.md` are cheap to rename or remove.

Refs: A§16 (2026-11-23, the PO's commit 8d3dcb6 changed `### `xontrib` [open]` in `docs/builtin_unix_commands.md` to `[provisional]` and removed the agent's proposal; found red by T21.7; confirmed by the PO 2026-11-23: "ok"). By: the PO.

## 142. A builtin's name inside a user's alias of that name

Inside the body of a user's alias named like a builtin (`aliases["cd"] = mycd`, `alias cd='cd /tmp && pwd'`), the name runs the builtin that the alias replaced (the entry `mark_system` kept); `command NAME` runs it too. A replaced system list alias (xonsh's `ls`) is gone, as in bash. Options: (b) the program of that name, xonsh's reading through its alias stack (`cd` is then "command not found"); (c) bash's function rule: the name calls the function again, with a `builtin` command to reach the builtin (xoxo has none).

Why: S§13.1 says a running body's own name is no alias, and a builtin is a command, not an alias, to the user; bash's alias `alias cd='cd /tmp && pwd'` reaches the builtin the same way. Today the name reaches xonsh's table again: three calls of the function, then xonsh's "Recursive calls" error, or "command not found" for a text alias.

Refs: S§13.1, A§10.8 (2026-11-23, the M21 review; T22.0a). By: an agent.

## 143. `$PWD` follows the real directory

`sync_pwd()`: when `$PWD` is not an absolute path naming the directory `os.getcwd()` names (`os.path.samefile`), it becomes `os.getcwd()`; otherwise it is kept with its symlinks; a removed cwd leaves it. Run before each prompt and in the `cd`, `pushd`, `popd`, `dirs` wrappers (T21.10), and when xoxo reads `$PWD` or starts a command (T23.0b). `$OLDPWD` is not touched. Interim: `on_chdir` is not fired. Options: (b) fire `on_chdir(olddir=<old $PWD>, newdir=<cwd>)`, so xontribs and prompt tools that load state on a directory change see a bare `os.chdir` too. Since T23.0b an assignment of another directory lasts until the next read (`$PWD = "/x"` then `echo $PWD` prints the real one; bash keeps `/x` until `cd`). Option: (c) sync only when `os.getcwd()` differs from the cwd seen at the last sync, so an assignment lasts until a real directory change, as in bash (also one `getcwd` instead of a `getcwd` and two `stat`s per read).

Why: The kernel's cwd is the real state; bash checks `$PWD` against it the same way. A path that a bare `os.chdir` reached through a symlink comes back resolved (`$PWD` cannot know the link).

Refs: S§4.4, A§10.5, A§10.6 (2026-11-23, the PO's note on where the current directory lives; T21.10, T23.0b). By: an agent (the `on_chdir` part; the M23 review, the interim for an assignment).

## 144. `$?` after a Python statement

A top-level statement that runs no command (not a list, `$ L`, `![…]`, `!(…)` or `$(…)` statement, nor a chain ending in U) and ends without an exception sets `$?` to `<returncode=0>` after it ended, so `print($?)` still sees the failure. An exception keeps `_status_after` (decision 67): `x = $(false)` raises, so `$?` is 1. Interim: the same when the statement ran commands that did not raise (`r = ![false]`, `if $ false: …`, a `try` that caught a failed `$(…)`), in scripts too (a script whose last statement is Python exits 0). Options: (b) such a statement leaves the status of the last command it ran outside a condition, 0 if none (bash's rule for its compound commands: `r = ![false]` gives 1, `if $ false: …` 0).

Why: bash's assignment is a command whose status is 0; the prompt (`on_postcommand`'s `rtn`, starship) must not show a failure for a statement that succeeded. (b) needs a counter of commands run per statement.

Refs: S§6.1, S§9.2 (2026-11-23, the PO: the prompt shows a failure after `false` then `x = 1`; T21.11). By: an agent.

## 145. xoxo's builtins alone run without xonsh's pipeline

A builtin of `define_builtin` (`alias`, `unalias`, `shopt`) or `define_source` (`source`, `source-xoxo`) that is alone in a whole pipeline runs as a function alias does alone (decision 137): `backend.alias` gives it as a `FunctionAlias` (`builtin_alias`) while the table holds xoxo's entry, and `Ops` runs it as a group, with its redirections, stdin and capture. In a pipeline, with `&`, after `command`, or replaced by the user's entry, it stays in xonsh's pipeline. An `exit` in a sourced file leaves the shell without the `source F: exit status N` line (bash's behaviour). xonsh's builtins in `MAIN_THREAD_BUILTINS` (`cd`, `pushd`, `popd`, `dirs`, `jobs`, `which`, `showcmd`, `source-bash`, `-zsh`, `-sh`, `-foreign`) take the same path through xonsh's own call (`_caller`, as a user's function); an allowlist, each read for `spec`, `stack` and the terminal. Left out: `command` (its function answers `-v`/`-V` only; `start` rewrites the rest), `fg`, `bg`, `disown`, `exec`, `xexec` (the terminal, process groups), `trace` (reads `spec`), `exit`/`quit`/`EOF`, `xontrib`, `xcontext`, `source-xonsh`.

Why: xonsh's pipeline costs about 2 ms per command for a callable alias (a thread, its readers, the `$ARGS` swap, whose writes each scan every variable pattern); the builtin's own work is 0.45 ms. 300 `alias` lines: 0.91 s → 0.26 s; 300 `source-xoxo` lines: 0.42 s → 0.23 s; 300 `cd .`: 0.80 s → 0.26 s.

Refs: A§10.8 (2026-11-23, the PO: `source-xoxo` of a file of 78 `alias` lines took 0.42 s against 0.22 s for `source-bash`; scope confirmed by the PO). By: the PO, 2026-11-23.

## 146. Test cases as `.xo` files; the expected lowering as Python code

The lowering table and the `xoxo -c` table are case files, `tests/cases/*.xo`, one per topic of `../../docs/language_tour.md`, read by `tests/xocases.py`. A case is the xoxo text as typed; `#> ` lines give stdout, `#? N` the status; `#=` alone is followed by the expected lowering as plain Python code up to the next blank line, compared with the lowering as an AST (`ast.dump`), so it may be laid out over several lines. Options: (b) `#= ` comment lines holding `ast.unparse`'s text (the first draft): one line per statement, not highlighted; (c) `ruff format` for the layout: one bracket per line, about 8 times the lines of a hand layout. Cases with compile errors stay in their topic's file. `tests/cases.py`, programs without expectations used as input by property, highlighting and timing tests, became `tests/programs.py`.

Why: a case is most readable as xoxo text and Python text that the editor highlights (xoxo-lsp reads the expected code as P: every expectation starts with an assignment, a keyword or a call). An error case only marks its own lines: the highlighter and the scanner's errors are local, the compile check shows the first error.

Refs: TASKS.md T24.5 (2026-11-23, the PO: "ce qui devrait être le plus lisible, c'est la sortie. Et ça, c'est du Python"). By: the PO (the expected lowering as code), an agent (the rest).

## 147. The placeholder of a value pipe is `it`

The function side of `|>` and `<|` binds the name `it` (free occurrences only: a lambda, a comprehension or a nested value pipe that binds it shuts it out); a side that starts with `.` is `it.…`; any other side is called with the value.

Options: `_`, as in Coconut's implicit lambdas: it collides with the throwaway variable, `case _:`, gettext and the REPL's last value.

Why: `it` is a free name in those places; `.name` shortens the commonest case, a method call on the previous value.

Refs: `docs/language_reference.md`, The function side (SPEC §6.2, removed in T24.7b). By: an agent, from the spec.

## 148. Coconut and xonsh syntax that xoxo does not take

**`$[…]` superseded by decision 163.**

From Coconut: partial application `f$(x)` and iterator slicing `x$[a:b]` (they collide with `$(` and `$[`). Left for later, compatible with the grammar: starred and none-aware pipes, composition `..`, none-aware operators, implicit lambdas `(=> _ + 1)`. Not planned: implicit application `f x`, operator functions, pattern matching, `data`, `where`, tail call optimization. From xonsh: `${expr}`, macros, `?`/`??` help suffixes, backquote globs (`g"…"` instead: decision 154), `and`/`or` between commands, decorator aliases, the `e>o` redirections, `$[…]`, `@$(…)`; `p"…"` path strings: superseded by decision 152; `@$(…)` may come back as sugar and is an error meanwhile. Extended globs: decisions 113 and 139.

Why: partial application and iterator slicing collide with `$(` and `$[`; for the rest, the errors carry a hint that names the xoxo form.

Refs: `docs/language_reference.md`, Not included (SPEC §6.4, removed in T24.7b). By: an agent, from the spec.

## 149. `$?` is a `Result`, and it does not compare with an `int`

`$?` in Python is the `Result` of the last pipeline; `Result == int` raises `TypeError` ("use `.returncode`"). `$LAST_RETURN_CODE` is the `int`.

Options: an `int` (then `if $?:` would mean failure, the opposite of `if $ cmd:`).

Why: `if $?:` means success, as `if $ cmd:` does; a comparison with an `int` is where the two readings of a status collide, so it fails loudly.

Refs: `docs/language_reference.md`, The Python side (SPEC §6.1, removed in T24.7b), decision 30. By: an agent, from the spec.

## 150. Left out of the language, and not specified on purpose

Left out, none needed by the design: a `glob()` helper or a word-list form for P (superseded by decision 154), a `lines` helper, `$'…'`, `>(…)` (`<(…)`: decision 197), streaming P stages, path literals (superseded by decision 152), groups as stages of a pipeline, captures in the middle of a pipeline. A short form for an env var that holds a command with arguments (`$EDITOR`, OPEN-M) is not given either: `@(shlex.split($EDITOR))` says it (decision 19). The order in which the commands of a pipeline start is not specified, so a runtime that starts them one by one, each connected to the previous, would also conform; the xonsh backend gives its whole pipeline to xonsh at once (decision 1). `Job` is not awaitable: the language waits implicitly, so code that runs commands is ordinary synchronous Python (the spec's `await job` was never built). Builtins (`cd`, `exit`, …), job control, history, the prompt and the error-raising options belong to the runtime and have no syntax.

Why: each is a feature to add when someone needs it, compatible with the grammar; none changes what exists.

Refs: SPEC §13 and §15 (removed in T24.7c), `docs/language_reference.md`, Not included. By: an agent, from the spec.

## 151. xonsh's variable-pattern lookup is replaced in xoxo, with a cache that cannot be stale

`runtime/xonsh_env.py` (imported by the backend) replaces `Env._find_var_pattern` with a version that answers as xonsh's does for every key and scans only what can hold a `VarPattern`: the defaults that are one (2 of 159, a cached tuple on `_vars`, which becomes a `dict` subclass that drops the tuple on any write), and the values of `_d` only once a `VarPattern` was stored in any `_d` by any thread (`InternalEnvironDict._may_hold_pattern`, set by `__setitem__`, `set_locally`, `set_local_overrides`, `|=`; never cleared). Without a user-set pattern, a lookup costs 2 matches instead of 280 `isinstance` checks. A user-set pattern, or one set to `None`, keeps xonsh's order and answers (the original method is kept as `Env._xonsh_find_var_pattern` and the rows compare both). `test_xonsh_compat` fails when the method's source (hash), the methods of `InternalEnvironDict`, or the writers of `Env._vars` change.

Options: (a) a fix in xonsh and a pull request, xoxo pinning the release that has it: an agent here cannot make the pull request, and the pin would wait for it. (c) both: (b) now, removed when (a) is released: that is (b) with the note below. A cache keyed on the key (xonsh's `Env` would need an invalidation hook on every write to `_d`, which is the same tracking, for more memory).

Why: a write of a variable outside the defaults cost 385 us, `Env()` 15 ms, the same scan again for each `$ARGS` swap of a callable alias (decision 145). Measured (this machine, 126 inherited variables, temp HOME given to xoxo only): `Env()` 14.9 ms → 1.3 ms; one write of a variable outside the defaults 385 us → 9 us; first prompt in a pty, median of 8 after a cold run, 250 ms → 238-243 ms; 300 `alias` lines through `source-xoxo` (whole `xoxo -c`) 0.385 s → 0.377 s. Remove `xonsh_env.py` and its rows when xonsh keeps the pattern names itself (to propose upstream: the same two caches, in `Env`). Expected about 50 ms; measured about 15 ms, about 4% of start-up.

Refs: TASKS.md T25.2 (PO, 2026-11-24, M25). By: an agent.

## 152. p-strings in P

`p"…"` works in P as in xonsh, with the differences below. The prefix is one lowercase `p` with `r`, `f`, `rf` or `fr` in any letter case and any order (`p`, `pr`, `rp`, `pf`, `fp`, `prf`, `rpf`, `rfp`, `pfr`, `fpr`, `frp`): every prefix xonsh takes, and the orders its regex forgets. `P`, `pb`, `pu`, `pt`, `pp` are not prefixes (a name, then a string, as before); no valid Python changes meaning, since a name glued to a quote is a syntax error in Python. The scanner emits `PATH_OPEN` (the prefix), the literal from its quote, and a zero-width `PATH_CLOSE`; the lowering is `__xoxo__.path(<literal without its p>)`. The value is `pathlib.Path(backend.expand_path(s))`: `s` is the literal's value (after its fields, for `pf`), expanded by xonsh's own `expand_path` through the backend (`$NAME` when set, `~` at the start and after the first `=` and each `:` after it, while `$EXPAND_ENV_VARS` and `$XONSH_SUBPROC_ARG_EXPANDUSER` are on), so the expansion is xonsh's by construction; a compat row pins it. A plain `pathlib.Path`, not xonsh's `XonshPathLiteral` (no `.cd()`, which would have to go through the backend's `chdir` to keep `$PWD`): the backend gives data only. A p-string next to another string on one line (`p"a" "b"`, `"a" p"b"`, `p"a" p"b"`) is a scanner error, where xonsh joins two p-strings. In a word, a p prefix glued to a quote is decision 14's error. In completion, a `~` at the start of a p-string is the home directory, and `p"…".` completes the attributes of `pathlib.Path`.

Options: the PO's question: (a) xonsh's expansion through its `expand_path` (chosen: "like strings.rst", `${NAME}` and an unset `$NAME` stay as typed); (b) xoxo's word rules (`$NAME` and `${NAME}`, unset is an error, `~` as in a word), a function of xoxo's runtime in place of the backend call: changes only `semantics.path` and the docs. A `.cd()` subclass of xoxo's own `Path`: the method would need the backend to change the directory and `$PWD`.

With (a), `~` is `os.path.expanduser`, which reads the process's `HOME`, while a word's `~` is xoxo's `$HOME`: after `$HOME = "/foo"`, `echo ~/a` and `p"~/a"` differ (xonsh gives the old home for both). Also: `os.p"x"` is an error ("a xoxo form cannot be used here"), and `case p"x":` is a call pattern that raises `TypeError` when it runs (documented, not diagnosed).

Why: the PO asked for p-strings "like xonsh's strings.rst"; reusing `expand_path` keeps the same answers across xonsh upgrades with one compat row.

Refs: TASKS.md T25.3, the PO 2026-11-24; `docs/language_reference.md`, Path strings. By: an agent (interim for the PO's question: (a)).

## 153. An alias name is any file name

The builtin `alias` accepts any name that could be a file name: not empty, no `/`, no NUL. `NAME=TEXT` is cut at the first `=`, so a name never holds one there. A quoted word (`'a b'`) already triggers an alias.

Why: an alias should differ as little as possible from a command, and a command can be any file name. Bash refuses blanks, quotes, `$` and metacharacters; xoxo's old list was close to that and also refused `[`, which bash accepts (`alias '['=…` failed).

Refs: the PO, 2026-11-25. By: the PO.

## 154. g-strings in P

`g"…"` is the list of the paths that match its content, read as one U word, as an argument of a command is (`$NAME`, `~`, braces, etc.; substituted values are literal).

Options: a Python literal expanded by xonsh's `globpath`, as `` g`…` ``.

Why: one set of rules for a pattern in a command and in Python (`ls $D/*.py`, `g"$D/*.py"`), on one implementation (`expand_word`); a substituted value cannot inject a glob.

By: the PO, 2026-11-27.

## 155. The line after an opener, and its closer

At the prompt, Enter at the end of an incomplete input whose last line ends with an opener that is still open (`$(`, `@$(`, `@(`, `![`, `!(`, `${ `, `{ `, `( `, or a Python `(`, `[`, `{`; a comment may follow it) starts the next line with that line's indentation plus four spaces (`INDENT_STEP`), one step however many openers end the line (`echo @(f(`). Nested over lines, each such line adds its step (`echo $(` ⏎ `    ls @(` ⏎ gives eight spaces). Any other continuation keeps the last line's indentation, as before: text after the opener (`x = (1,`), a trailing `|`, a backslash, an open quote, a word's bracket (`[ -f x`). After a header colon, decision 103's rule is unchanged, so `for x in $(` ⏎ `    echo a b` ⏎ `):` indents the block four past `for`. A closer `)`, `]` or `}` typed on a line that holds only blanks, when it closes the innermost frame open before the cursor, first replaces those blanks with the indentation of the line that holds that frame's opener (`echo @(` ⏎ `    2+2` ⏎ `)` puts `)` at column 0). Enter away from the end of the text and Shift+Enter are unchanged (a bare newline; the line's indentation).

    echo @(⏎
        2 + 2⏎
    )⏎

Options:
- Width: (a) the line's indentation plus four (chosen); (b) the opener's column plus four, as decision 103 measures a block from its header's keyword (`echo @(` ⏎ nine spaces); (c) the column after the opener (PEP 8's visual indent).
- When: (a) only when the opener ends the line (chosen: PEP 8's hanging indent; `x = (1,` keeps today's behaviour); (b) on every line inside an open bracket.

Why: the PO's outline (T27): the next line indented, as after a header. Python's REPL (3.13) indents only after a colon and xonsh copies the line's indentation (its `$INDENT` only after a colon); PEP 8 and black indent a hanging continuation one level past the line, and close it at the line's column, as in the PO's example. Indentation inside a bracket or a xoxo form is not significant (Python's implicit joining; a U list ignores it), so the inserted blanks change no meaning, tabs included (a tab-indented line gets its tab, then four spaces).

Refs: TASKS.md T27; decisions 97, 103; `docs/interactive.md`, Enter and several lines; `docs/keys.md`. By: an agent, 2026-11-27 (the PO's outline: the indent; the closer is the PO's question, interim (a)).

## 156. A line wider than the screen wraps to column 0

Like in Xonsh, at the prompt, the part of a line that prompt_toolkit wraps at the right edge of the screen starts at column 0, with no prefix; a line after a newline (a continuation line) still starts with blanks as wide as the prompt's last line, as before.

It's a simple ptk option the user can override: `prompt_continuation` in `config.prompt_toolkit`.

    my > super > duper > prompt $ echo aaaaaaaaaaaaaaaa bbbb |
    cccc dddd                          # the wrap: column 0
                                  echo next line   # a continuation: under the prompt's end

No xonsh's `$MULTILINE_PROMPT` for now.

Refs: decision 155; `docs/interactive.md`, Enter and several lines.

## 157. Blanks in a g-string

An unquoted blank or `;|&<>` in a g-string is an error, hint "quote or escape it".

Options (PO question): (a) the error, cheapest to undo; (b) literal text, as `glob.glob("a b*")` and xonsh (touches the scanner and the docs).

By: an agent, 2026-11-27.

## 158. Capture flags at the end of the form

Supersedes 57's placement: the flags are a word `-` and letters after a `|`, last in `$(…)`, `![…]` or `!(…)`: `$(make |-e)`, `![make; make test |-oe]`, `!(pytest -x |-o)`. Letters and defaults as before. Blanks may come before and after the flag word (`$(ls | -e )`). They cover the whole form, every list in it (`$(a && b |-e)` captures `a`'s stderr too). After a `|` on the same line, an unquoted `-` and letters followed by a word end is always the flag word: elsewhere (`$(a |-e b)`, `ls |-e`, `${ ls |-e }`) it is an error; a command of that name is quoted (`$(a |'-e')`).

Options: blanks after `|`: (a) allowed (built); (b) only the glued `|-e`, `| -e` running a command `-e`. The old form: (a) an error (built); (b) still accepted.

Why: the PO's spelling (the stream choice reads after the command, as a redirection does). A command whose name starts with `-` is so rare that taking the unquoted word costs nothing, and an error is cheaper to undo than a second reading.

By: the PO, 2026-11-28 (the form, quoting); an agent (blanks, the errors).

## 159. Open string aliases, trailing blank, `source-foreign` texts

Extends 135, supersedes 136's "a trailing blank means nothing":

- A text may end in `|`, `|&`, `&&`, `||` or `;`: the user's words are the command after it, looked up as an alias again; no words is a run-time error. Checked at definition: the text and a placeholder command must compile. A text ending in Python (`|>`) stays refused.
- A text ending in a space or tab makes the next word an alias too (bash), when that alias is one command of words only.
- `source-foreign` keeps the text of each alias that xonsh splits into words (a wrapper over `foreign_shells.parse_aliases`); xoxo compiles that text, else `$ ` and the text (a first word that is a Python keyword: `pass show`, ImageMagick's `import`), else keeps the words and prints why (`firefox &`, `<(…)`, `$'…'`: broken as words too, but no longer silently).

Options: textual expansion before parsing (bash's): rejected, as the scanner and highlighting would depend on the alias table, a file compiles whole before its `alias` lines run, and `@(…)` heads stay dynamic. For `source-foreign`: nothing (`|`, `~`, `$EDITOR` stay broken); expanding the words only (two rules for one file).

Why: closer to bash's "the text is a prefix" without giving up compile-once; xonsh splits `ls | less` into words, so such bash aliases were wrong.

By: the PO, 2026-11-28 (prefix, trailing blank, `source-foreign` only for lists); an agent (the placeholder check, words-only after a blank).

## 160. `set -o` and `set -x`

**Errors for `-e` and `-u` superseded by decision 191.**

`set -o NAME` and `set +o NAME` are `shopt -s NAME` and `shopt -u NAME`; `set -o` alone lists as `shopt` does, `set +o` prints `set -o NAME` or `set +o NAME` lines. `set -x` and `set +x` are `trace on` and `trace off` for the code that runs them; there is no `xtrace` option. Any other letter is an error (status 2), with the reason for `-e` and `-u`; `set` alone is a usage error.

Options: an `xtrace` field of `config`: the PO did not want it. `set` alone listing the variables (bash): not built.

Why: bash's spelling, for one small builtin; tracing stays xonsh's tracer.

By: the PO, 2026-11-29 (the two aliases, no `xtrace`); an agent (listings, errors).

## 161. The right prompt

`config.right_prompt`, empty by default: what `config.prompt` is (a string, or a callable run with `$?` kept, whose failure is reported once), shown on the right of the first line as prompt_toolkit's `rprompt` (hidden when the input reaches it). It is computed once per prompt, after the left one. Starship: `lambda: $(starship prompt --right --status=@($?.returncode))`.

Options: `config.prompt_toolkit["rprompt"]`, which works today but is re-run at each render and does not keep `$?`; computing both prompts in threads at once (saves about 80 ms with Starship, but `$?` and the runtime are not thread-safe).

Why: xonsh's `$RIGHT_PROMPT`, with the left prompt's contract.

By: the PO, 2026-11-29 (Starship's right prompt); an agent (the field, sequential).

## 162. A command name that does not exist is highlighted

A command name that is a plain word (none of `/ \ ' " $ @ ~ * ? [ ] { } =`) and is not an alias, a builtin or an executable on `$PATH` gets the class `u.command.unknown` (bold red; it inherits `u.command`'s style). The REPL's lexer checks it against a snapshot of `Backend.command_names`, taken when the completion warm-up ends and refreshed before each prompt; before that, nothing is marked. As in fish, a name is marked while it is typed (`gi` until `git`).

Options: leaving the word at the cursor alone (prompt_toolkit caches the lexing by text, not by cursor); checking paths too (a file system call at each render); a class of `syntax.highlight` (it would need runtime state, and the LSP would inherit it).

Why: fish's red, the PO's request; a set lookup keeps F8.

By: the PO, 2026-11-29 (the wish, from the warm index); an agent (the class, the plain-word rule).

## 163. `$[…]`, the uncaptured form

Supersedes the `$[…]` error of 52, 57 and 148. `$[L]` runs `L` with its stdout and stderr on the shell's own (descriptors 1 and 2 as the session found them at its start), whatever captures or redirections surround it, here or in a caller: a function alias that runs `$[echo working]` shows `working` even inside `x = $(f)`. Standard input is unchanged. Otherwise it is `![…]`: lists separated by `;` or newlines, `L` ends in U, the value is the last list's `Result`, it never raises, P only (a statement that starts with it is P; in a U word it is an error); no capture flags and no `&`.

Options: the value `None` (xonsh's); raising as `$ L` does in a script; `/dev/tty` instead of the session's descriptors (wrong for `xoxo script.xo > log`).

Why: the PO: "like xonsh if not especially complex": output that no caller can capture. As the twin of `![…]` it costs a token and an `Ops` method.

By: the PO, 2026-11-29 (the meaning); an agent (the `Result`, never raising, the session's descriptors).

## 164. Any value to stdin [provisional]

A value left of `|$` or right of `<|` that is not `str`, `bytes` or an iterable is its `str()`, as is an element of an iterable that is neither `str` nor `bytes` (`3`, `None`, `[1, 2]`); no longer an error.

Options: `None` as empty input; `json.dumps` for containers (`|> json.dumps` says it). Why: what `print` would write; one rule. By: the PO, 2026-11-29 (any value); an agent (`str()`, `None` included).

## 165. `[[ … ]]` runs in bash

Supersedes the `[[` hint of 73. `[[ … ]]` as a command: xoxo scans it (inside, `&&`, `||`, `!`, `(`, `)`, `<`, `>` are `[[` operators; the right side of `=~` is read as bash reads it), expands each operand by its own rules (`$NAME`, `$(…)`, `@(…)`; no splitting, no glob), and runs `bash --norc --noprofile -c '[[ … ]]' bash ARGS…`, where each operand is `"$N"` if it was quoted and `$N` if not (so `== $p` stays a pattern). The status and stderr are bash's. An operand of `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge` that is not an integer is xoxo's error, before bash; `-o` is an error; `BASH_REMATCH` is not kept.

Options: reimplementing `[[` in xoxo (a second copy of bash's rules, never quite the same); the raw text to bash (bash's `$(…)`, no `@(…)`); `source-bash` (an environment dump per test).

Why: bash's semantics with no copy of them; bash sees values, never the user's text. The integer check closes bash's arithmetic on values (`a[$(cmd)]`). About 1.5 ms a test.

By: the PO, 2026-11-29 (bash's `[[`, not a copy); an agent (operands as arguments, the integer check).

## 166. `((` as a command

A command that starts with `((` whose inner `(` closes right before the outer `)` (`((i++))`, `(( n > 3 ))`) is a scanner error with the hint `@(…)` for arithmetic and `( (…) )` for a nested subshell; nothing runs. Any other `((` is nested subshells, as today (`((a || b) && c)`).

Options: `((` always an error (OSH's, and 111's rule for `$((`); no check (today: `i++: command not found`).

Why: bash's own rule (it reads arithmetic exactly when `((` matches `))`), so only what bash reads as arithmetic is refused.

By: the PO, 2026-11-29 (matching `))`); an agent (the hint).

## 167. The server's whole-file shadow

`compiler.file_shadow` renders a file that parses as one Python text for jedi: the compiler's rewriting of the module (decision 95 included), where a hole that holds P regions (`@(…)`, a list's operands, `@ X`) is a call of its placeholder with those regions as arguments, so every P region is at its place. A preamble types each placeholder: `$(…)` `str`; `![…]`, `$[…]`, `$?` and U statements `Result`; `!(…)` `Job`; `$NAME` `str` or `list[str]`; `g"…"` `list[str]`, `gp"…"` `list[Path]`; `__xoxo__` `Ops`, `@.` `AtSession`. A position map goes both ways. A value pipe has no type (`x | __xoxo_vp__ | f`). The compile check's job builds it, from its own parse.

Options: from the tokens, as the completion shadow (no blocks); xonsh-language-server's text substitution (a second reading of the language).

Why: the rewriting already maps every piece back (E5); a function of the text that runs nothing (P2). Decision 96 (c) is the REPL's completion: unchanged.

By: an agent, 2026-11-29.

## 168. A file that does not parse

jedi's requests read the last shadow that parsed, with the text changed since then copied in as it is (widened to the forms it touches); jedi recovers from the errors. No shadow yet: no answer.

Options: no answer while the file does not parse; the last shadow through the unchanged prefix and suffix only.

Why: while a call is typed (`f(a, `) the file does not parse, and signature help is for that moment.

By: an agent, 2026-11-29.

## 169. jedi's queries in the server

Hover, definition, references and signature help run `jedi.Script(shadow, path=the file)` on the completion's jedi worker, each waiting up to `config.completion_timeout`, then answering nothing; `jedi: false` turns them off. `lsp.python` holds them; `completion.providers.jedi.submit` hands it jedi, which no other module imports.

Options: a second worker (jedi's caches are global); `jedi.Project` with the workspace.

Why: one jedi at a time, one guard against imports (decision 89), one parse cache.

By: an agent, 2026-11-29.

## 170. References in the file

`textDocument/references` lists the uses in the document only (jedi's `scope="file"`).

Options: `scope="project"`: jedi parses every `.py` file under the project root (seconds on a large tree), and `.xo` files are not Python to it.

Why: a name a xoxo file defines is used in that file only.

By: an agent, 2026-11-29.

## 171. Document symbols

From the Python AST of the last shadow that parsed: `def` and `class` with their nesting (a `def` in a class is a method), and the names assigned at module and class level, statements under `if`, `for`, `with`, `try` included. Not: imports, a function's locals, `$NAME = …`.

Options: the lowered tree (only when the whole file compiles); jedi's `get_names` (a wait on the worker).

Why: what Python outlines show; no jedi, and an answer whenever the file once parsed.

By: an agent, 2026-11-29.

## 172. Pull diagnostics

When the client says it pulls (`textDocument.diagnostic`: LSP4IJ, VS Code), the server answers `textDocument/diagnostic` and pushes nothing; otherwise it pushes (decision 126). A pull checks the current text in the request's thread, with no delay of its own (the client debounces); its `resultId` is the version, and the same version gives `unchanged`.

Options: push only; both (VS Code shows both lists).

Why: the client knows when it shows the file; LSP4IJ pulls after each change with a debounce (its `LSPSupport.md`).

By: an agent, 2026-11-29.

## 173. SyntaxWarnings of the check

A `SyntaxWarning` of the check (`"\d"`, `x is 1`) is a Warning diagnostic on its line. Each thread collects its own: `compiler.pywarnings.install()`, called once before the server's threads start, replaces `warnings.showwarning` by a function that gives a `SyntaxWarning` to the calling thread's collector, if it has one, and anything else to the previous function; the lowering skips `catch_warnings` while a collector is active.

Options: `catch_warnings` under a lock (it still swaps the filters of every thread: another thread's warning is caught or lost); 3.14's context-aware warnings (not on 3.13, an interpreter flag); a subprocess.

Why: `catch_warnings` swaps module globals; two checks that overlap in pygls's pool can leave the swap in place. The REPL keeps it (the main thread compiles).

By: an agent, 2026-11-29.

## 174. Completion reads an alias's text

An argument of a command named by a string or list alias is completed as what the alias's text expands to: its last command's words, as the completion analyzer reads the text, replace the name (`ll -⇥` with `ll='ls -l'` asks carapace about `ls -l -`); their first word is looked up again (each name once), and after a text that ends in a blank the next word too (decision 159: `sudo ll -⇥`). Inside `alias NAME='TEXT` or `"TEXT` the text is completed as a command line, each candidate escaped for the quote and with no trailing space (it would make the alias chain). A function alias, or a text that is not a command, is completed as itself.

Options: the words of `TextAlias.build` (it expands `$X`, globs and `@(…)`: code would run on Tab); nothing (carapace does not know the alias's name).

Why: bash's `_complete_alias` and fish's `--wraps` read the text the same way; completion stays a function of the text and the tables, nothing runs.

By: the PO, 2026-12-02 (the wish); an agent (the textual reading, no trailing space).

## 175. The terminal through `/dev/tty`

In an interactive session xoxo gives the terminal to a job through a descriptor of its own: `/dev/tty`, opened by `setup_interactive` (close-on-exec, kept for the session), else a copy of fd 2 when it is a terminal, else xonsh's fd 2. xoxo's function replaces `xonsh.procs.jobs.give_terminal_to`, with xonsh's body and the errors it ignores.

Options: fd 2 (xonsh's: fails while fd 2 is a capture's file); the session's copy of fd 2 (`own_streams`: not a terminal after `xoxo 2> log`); fd 0.

Why: bash's `shell_tty`; `$(bash -ic … |-e)` and decision 145's groups in such a capture stopped the child (status 148).

By: an agent, 2026-12-02.

## 176. A destination per thread in a threaded function alias

Inside a function alias that runs in xonsh's thread (decision 137), a form that swaps descriptors 0–2 (decision 3: `$(…)`, `${ … }`, `![… |-o]`, `$[…]`, a redirected group) changes the thread's descriptors only: the commands it starts get them as `/dev/fd/N` redirections, and Python's `sys.stdout`/`sys.stderr` follow through xonsh's per-thread dispatchers. Python's `sys.stdin` and the terminal stay the process's.

Options: an error with the hint `$(NAME …) |$ …` (built until T36.8); the process-wide swap (it races with the pipeline). Why: the alias means the same in a pipeline as alone. By: an agent (2026-12-02; T36.8).

## 177. No echo while the prompt is computed

**Superseded by decision 179** (ECHO stays off through prompt_toolkit's exit).

While the REPL computes the next prompt (`config.prompt`, `config.right_prompt`, the command index refresh), the terminal's ECHO is off (stdin a terminal only; `TCSANOW`, typeahead kept); it is restored in prompt_toolkit's `pre_run`, just before its raw mode. Keys typed meanwhile are read by the next prompt instead of echoed by the kernel: held Enter under a slow prompt (Starship) gives one prompt line per Enter, no blank lines.

Options: reuse the last prompt after an empty input (Enter would no longer refresh a git status or a clock); reuse it only when keys are waiting (the first slow prompt still echoes); nothing.

Why: the blank lines are the kernel's echo of Enter in cooked mode while the prompt is computed; turning echo off keeps every prompt fresh and touches nothing else.

By: the PO, 2026-12-02 (the wish, only if clean); an agent (no echo).

## 178. Rename in the language server

`textDocument/rename` renames a Python name that the file defines, in this file only (decision 170): its definitions and uses, from jedi's references. Refused, with the reason as the error: a name defined in another file, a builtin, a name bound by an import, a use whose source text is not the name, a new name that is not an identifier or is a keyword. `textDocument/prepareRename` gives the name's range, or nothing where rename is refused.

Options: jedi's `Script.rename` (it edits other files and follows imports); every `.xo` file of the workspace (no index of them).

Why: what the server can check from one file; an imported name belongs to its module.

By: the PO, 2026-12-02 (rename); an agent (this file, the refusals).

## 179. No echo between commands

In the REPL the terminal's ECHO is off from the end of a command to the start of the next one: through the job notices, the prompt's computation, prompt_toolkit and its exit, and any empty input (stdin a terminal only; `TCSANOW`, typeahead kept). It is turned on just before a command runs (hooks included) and when the REPL loop ends. prompt_toolkit's raw mode, entered with ECHO off, leaves it off at its exit. Supersedes 177 (ECHO back on in `pre_run`, so prompt_toolkit's exit restored it and an Enter typed then was echoed).

Options: off again as soon as `prompt()` returns (prompt_toolkit's tail after its raw mode still echoes: the race narrows, it stays); off for an empty input only (no simpler).

Why: prompt_toolkit restores at its exit what it found at its entry; leaving ECHO off there closes the gap. Commands still run with it, and `run_in_terminal` turns it on (prompt_toolkit's cooked mode).

By: an agent, 2026-12-03.

## 180. Ancestor paths in `cd`

`cd \a\b` goes up one directory per name, each the name of the next ancestor of `$PWD` (logical, as `cd ..`): from `/home/me/src/app`, `cd \src\me` is `cd ../..`. The builtin `cd` rewrites the argument before xonsh's `cd` runs. Names that are not those ancestors are an error, status 1. A directory with the literal name wins; a trailing `\` is ignored.

Options: count the names without checking them; rewrite at compile time. Why: a line recalled from history in another directory fails instead of going elsewhere. By: the PO, 2026-12-03 (the wish); an agent (the check).

## 181. Completing an ancestor path

Tab on a bare `cd` argument that starts with `\` adds one level: `cd \⇥` gives `\src`, Tab again `\src\me`; a partial last name completes to the next ancestor's when it is a prefix of it. No trailing `\` and no space after it. Since decision 187: `\\src\\me\\`, up to the root.

Options: (a) the wish's `\src\` (Enter would continue the line: the user must delete the `\`); (b) every ancestor at once in the menu; (c) a typed name jumps to any ancestor further up. Why: the completed line runs as it is. By: the PO, 2026-12-03 (the wish); an agent (no trailing `\`).

## 182. A backslash before the cursor is part of the word

For completion, a `\` that ends the text before the cursor belongs to the word being typed, not to a line continuation: `cd \⇥` completes the word `\`, `ls my\⇥` the word `my\`.

Options: as before (a new empty word after the `\`: `ls my\⇥` offered every file); a pending escape (`my\⇥` → `my\ dir`, as bash). Why: the continuation needs the newline that is not typed yet. By: an agent, 2026-12-03.

## 183. Ancestor paths are a separable part

The feature is `runtime/ancestor_path.py` (standard library only) and `completion/providers/ancestors.py`, reached through `BUILTIN_SPECS["cd"]` in `completion.routes` and `wrap_cd` in `runtime.xonsh_builtins`. The candidate kind `"ancestor"` (`completion.results`) and its writing (`_ancestor_word` in `completion.quoting`) are in the core too.

Options: a `config` switch now (no default to choose yet); a plugin interface now (one feature to shape it). Why: the PO wants it loadable by the user later; two hooks are what a loader would register. By: the PO, 2026-12-03 (later optional); an agent (the seam).

## 184. `help NAME`

`help NAME` prints bash's `type -a` lines for NAME (a file reached twice by `$PATH` once, `os.path.samefile`), then the help of the first definition: a string alias's target's (the next definition when the target is NAME), a function alias's docstring, a builtin's (decision 185), a file's `man` page, else `FILE --help` with stdin from `/dev/null`, through `$PAGER`. Never a builtin's `--help`. `help` alone: its usage, which points to `help(obj)`. One NAME.

Options: zsh's `run-help` (a key between definitions); bash's `help` (builtins only). Why: one command for whatever a name runs. By: the PO, 2026-12-03; an agent (`/dev/null`, one NAME).

## 185. A builtin's help is its section of the builtins page

`help` shows a builtin's section of `docs/builtin_unix_commands.md`, then its parser's `format_help()`, else its docstring. The page is in the wheel (`xoxo/data/`), read from `docs/` in a checkout.

Options: (a) the wish: the parser's help, else the docstring (most of xoxo's builtins have none; xonsh's give their class's). Why: the page is the builtins' one home and has every builtin. By: an agent, 2026-12-03.

## 186. A bare `\` escapes any ASCII character but a letter or a digit

In a word outside quotes, `\c` is `c` when `c` is ASCII and not a letter or a digit (`\.`, `\-`, `\,` too), and stays `\c` before a letter, a digit or a non-ASCII character. Supersedes decision 14's list of U-special characters. `grep \.` now gets `.`, as in bash; `cd \\.config` names the ancestor `.config`.

Options: (a) decision 14's list (`\.` kept: `grep -E \d+\.\d+` worked unquoted); (b) bash's (`\c` is always `c`). Why: a rule that is easy to state; `\b`, `\d`, `\w` and `cd \src` still work. By: the PO, 2026-12-03.

## 187. Completed ancestor paths escape their backslashes; the root is `/`

Tab writes an ancestor path with each backslash escaped and one more at the end: `cd \⇥` gives `\\src\\`, Tab again `\\src\\me\\`. The root is the last ancestor, named `/` (`\\src\\me\\home\\/`, `cd` reads it as `../../../..`), with nothing after it. Supersedes decision 181's form.

Options: decision 181's `\src\me` (no final backslash: it would continue the line). Why: an escaped final `\\` runs as it is and shows the next level is one Tab away; the backslashes no longer depend on decision 186's rule. By: the PO, 2026-12-03.

## 188. A failure raises where its `Result` is dropped

Supersedes decision 18's statement rule and its "never raise" for `![…]` and `Job.wait()`. A failed `Result` raises `CommandError` where the code drops it: the value of an expression statement (a U statement, `![…]`, `$[…]`, `j.wait()`, a call that returns one) and the last operand of a dropped `&&`, `||`, `and` or `or`. Not where it is tested (`if`, `while`, `not`, `! p`, an operand of a chain but the last: `false && true` does not raise) or used (assigned, passed, returned, stored, in a tuple too: `![a], ![b]`). Inside `$(…)`, `${ … }`, `![…]` and `$[…]`, every list but the last is a statement; the lists of a group are checked as the statement that holds the group is (a tested `(false; x) || y` goes on, as in bash). The position is read from the text, the value checked when it runs. The rest of decision 18 stands: `$(…)`, `${ … }` and `@$(…)` always raise.

Options: (a) xonsh's: the last operand that ran decides (`false && true` raises), an assignment raises, and so does the outermost `and`/`or` holding a command, even in an `if`; (b) decision 18 (U statements only); (c) only where the text shows a `Result` (`j.wait()` would not raise). Precedent: Perl's `use Fatal qw(:void …)`, discouraged because a value used by accident silences the failure; here only the process forms and what returns them give a `Result`, and writing one asks for the status. Why: one rule for every form; bash's `set -e` for chains; positions are lexical, so there is no `if myfunc` trap. By: the PO, 2026-12-07 (the rule, `false && true`, `$(…)`); an agent (the run-time check, lists inside forms).

## 189. The prompt raises too

At the interactive top level, decision 188 applies as in a script. The prompt still displays the value of an expression statement (decision 194), a `Result` too (`![ls]` shows `<returncode=0>`), but displaying is not a use: a failed `Result` is displayed, then raises. The prompt catches the `CommandError` of a top-level statement as it does a bare command's failure: it prints nothing more (`$?` holds the `Result`) and skips the rest of the input; one raised inside a function keeps decision 18's message.

Options: decision 18 (the prompt only sets `$?`); xonsh's (raises; prints the error when `$XONSH_PROMPT_SHOW_SUBPROC_ERROR` is on); a displayed `Result` is used (no raise); a `Result` displayed only when it holds a capture, as xonsh hides `![…]`'s. Why: a line runs as in a script (`build; rm -r old` does not reach `rm` when `build` fails); what the prompt shows is the REPL's, not the language's. By: the PO, 2026-12-03, 2026-12-07; an agent (silent).

## 190. `pipefail`

A `shopt` option, off by default (`set -o pipefail` through decision 160): when on, a pipeline's `returncode` is that of its last command that failed, 0 when none did; `pipestatus` is unchanged. Its truth, `$?` and the raising rules follow.

Options: `$XONSH_PIPEFAIL`-like env var (xonsh has none). Why: bash's; one more `config` field, as `failglob`. By: the PO, 2026-12-03.

## 191. `set -e` and `set -u` are accepted; `+e`, `+u` are errors

`set -e`, `set -u`, `set -o errexit` and `set -o nounset` do nothing (status 0), so `set -euo pipefail` runs. `set +e`, `set +u` and the `+o` forms are errors (status 2): `set: +e: errexit cannot be disabled: a failed command raises unless its result is used (cmd || true)` and `set: +u: nounset cannot be disabled: an unset $NAME is always an error (${NAME:-default})`. Supersedes decision 160's error for `-e` and `-u`.

Options: decision 160 (`-e`, `-u` errors with the reason). Why: the bash script preamble runs unchanged; turning either off cannot be honoured, so it says so, in xoxo's terms ("raises", not "stops") and with the way out. By: the PO, 2026-12-03 (accept, refuse), 2026-12-07 (specific messages, "raises"); an agent (the wording, `-o` names).

## 192. `!(…)` captures stdout and stderr by default

Supersedes decision 57's default for `!(p)`: the `Result` of its `wait()` has `.out` and `.err` unless a flag removes them (`!(p |-E)`, `!(p |-OE)`). `![…]` still captures nothing by default.

Options: decision 57 (nothing, as `![…]`). Why: a job runs while the prompt is back, and its output would mix with what is typed; xonsh's `!(…)` captures too. A job that writes much keeps it in memory until `wait()`: `|-OE` leaves it on the terminal. By: the PO, 2026-12-07.

## 193. General guideline: A known option that changes nothing is accepted

A known option or capture flag that asks for what is already the default is accepted and does nothing: `$(… |-o)`, `![… |-O]`, `!(… |-oe)` (decision 192), `set -e` (decision 191). An unknown letter and `$(… |-O)` (no stream left: the form would have no value) stay errors.

Options: errors (built: they pointed at a probable mistake). Why: the PO's rule: a habit or a script from another shell, or a flag written to be explicit, is not a mistake. By: the PO, 2026-12-07 (the rule); an agent (`$(… |-O)` stays an error).

## 194. The prompt displays expression statements in blocks too

At the prompt, an expression statement is displayed in a block of the input too (`if c: 2 ** 0.5`, `for i in r: i`), as Python's and xonsh's REPLs do (compile mode `single`), but not in a `def` or `class` body. The rule of statements without effect does not apply to them there, as at the top level. A `Result` is displayed too (decision 189): `for f in fs: ![cp @(f) d]` shows one per file, `$ cp @(f) d` none.

Options: the top level only (built). Why: Python's and xonsh's REPLs; the same rule in a block as on its own line. By: the PO, 2026-12-07.

## 195. A path variable assigned a reference to itself keeps its old entries

`$PATH = "$PATH"`, `"/opt/bin:$PATH"` and `["/opt/bin", "${PATH}"]`: an entry that is only `$NAME` or `${NAME}`, in a path variable (an `EnvPath`) assigned a string or a list, is replaced by the entries it held, as in bash. Other embedded references (`"$PATH/x"`) stay as xonsh has them.

Options: xonsh's (the entry stays and is expanded at each read, which reads itself: `RecursionError` in any later command, the prompt's completion included); an error at the assignment. Why: the bash habit works, and the loop has no other meaning. By: an agent (T35.2).

## 196. No "feature ownership" rule

The docs and hints say what to write (`os.umask(0o22)`, `n = n + 1`), not that a feature "is Python's" or "belongs to Python". No decision rests on such a rule; each form refused stays refused, for its own entry's reason.

Why: the PO's word, 2026-12-07: there is no rule that each thing has one way to be done. By: the PO.

## 197. `<(L)` is a temp file

`<(L)` in a U word runs `L` to completion (as `$(…)`, a subshell) with its stdout in a temp file, and stands for that file's path; the file is removed when the command that names it ends. A failed `L` raises as `$(…)` does, before the command runs. `>(…)` stays reserved.

Options: bash's stream (a FIFO in the temp dir fed by a thread from a background `L`: concurrent, `L`'s status lost, more code); a refusal. Why: xoxo's failure rules need `L`'s status (decision 188); xonsh passes no descriptor to a child (E2). By: an agent (T36.10); the PO's question in STATUS.md.

## 198. `@name` in a word

`@name` and `@name(args)` are `@(name)` and `@(name(args))` at the start of a word or after a closing quote, and only when the word then ends or a quote opens. Text glued to them is an error (`@types/node`), not a literal: the reading of the same word would depend on what follows. The first word of a statement stays literal (decision 58).

Options: `.attr`, `[…]` and a second call after the name (Python's postfix: `@x.y`): left out for now, an error whose hint gives `@(…)`; bare text read as literal when it cannot be a name (`@scope/pkg`): refused, a word must not change meaning with its last character. By: the PO's wish, 2026-12-08 (T36.1).
