# OSH's differences from bash, and `strict:all`, against xoxo

2026-11-20. Question (PO): do the differences OSH assumes with respect to bash help to
steer xoxo's choices, and do some of xoxo's architecture choices already match them?

Sources: Oils `doc/known-differences.md` and the `strict:all` option group (14 options).
Companions: `2026-11-16_oils-runtime-study.md` (Oils as a runtime; YSH vs xoxo),
`docs/differences_from_bash.md` (the user's view).

Every xoxo behaviour below marked "checked" was run with `xoxo -c` today; what is not
marked "checked" comes from the spec or the architecture and was not run.

## 1. Short answer

**Yes, in three ways.**

1. **A lower bound on safe divergences.** OSH's goal is to run real bash scripts. Each
   entry of `known-differences.md` is a bash behaviour that a bash-compatible project
   judged not worth keeping, with its spec tests and real scripts to measure against
   (the Oils study counts 2700+ spec tests). xoxo has no
   bash-compatibility goal, so each of them is a divergence with no known cost. The
   reverse also holds: what OSH keeps identical to bash is what scripts rely on. xoxo
   keeps it too (double-quote escapes, `${NAME:-x}`, redirections, `&&`/`||`).
2. **A checklist for "fail loudly".** `strict:all` is the list of places where bash
   guesses silently. xoxo's default is the strict one, with no switch (architecture
   principle 5), so the group is a list to audit the default against. Result: 9 of the
   14 options are moot by construction, 2 are met, 2 show small gaps (§4), 1 needs
   nothing.
3. **A few concrete candidates** (§6), none of them large.

**Yes, several choices already match** (§5): lexical modes (OSH's "static parsing"),
no re-interpretation of values, static globbing, a fixed keyword list, a limited
look-ahead at statement start, `$?` set only by pipelines, the shell owning completion
quoting, errors that say what to write instead.

**What does not transfer:** OSH's opt-in model (`shopt` groups, lax by default because
of bash compatibility), `lastpipe`, extglob, its advice to group with `{ }`.

## 2. Why the lists transfer

OSH is lax by default and offers strictness as options, because it must run bash
scripts. xoxo is the other way round: no bash scripts to run (`source-bash` loads an
environment, nothing more), so the strict behaviour is the only one. Reading an OSH
option as "what would xoxo do here?" always has an answer; reading a `known-differences`
entry as "does xoxo take the same side?" tells where xoxo is closer to OSH than to bash.

A heuristic for open questions where bash has a quirk:

- OSH lists it: bash's behaviour was not worth keeping, so diverge with an error.
- OSH does not list it: scripts depend on it, so keep bash's unless Python's rule is
  better.

## 3. `known-differences.md`, entry by entry

Verdicts: **same** (xoxo takes OSH's side), **construction** (the construct does not
exist, so the question does not arise), **differs** (xoxo takes bash's side),
**gap** (xoxo does something worse than both).

| OSH entry | xoxo | Verdict |
|---|---|---|
| `printf %d abc` is an error | `printf` is `/usr/bin/printf` (checked): nothing of xoxo's to make strict | n/a |
| No dynamic parsing of `a[$(cmd)]` (`eval_unsafe_arith`) | No shell arithmetic, no arrays, no value is ever parsed as code (rule 4). Python's `eval` stays an explicit call in P | construction |
| Bare words in array indices | No `${a[…]}` | construction |
| `$((` always arithmetic; subshell in `$(` needs `$( (` | xoxo has no arithmetic: `echo $((cd /tmp && pwd))` runs a group inside `$(` and prints `/tmp` (checked); `$(( 1 + 2 ))` says `1: command not found` (checked; the hint is M14's name heuristic, T15.0b) | differs, see §6 #2 |
| `((` always arithmetic | `((true \|\| false) && true)` works as a nested group, status 0 (checked); `((i++))` says `i++: command not found` (checked) | differs |
| `[[ !(a == a) ]]` vs `[[ ! (a == a) ]]` | No `[[`. Extglob does not exist either: `@(` is always Python, so `echo *.@(py\|md)` is a raw `NameError` traceback (checked) | construction; message is a gap, §6 #5 |
| Here-doc terminator on its own line | No heredocs | construction |
| No spaces in `a[1 + 2]=v` | Same limited look-ahead at statement start (decision 16: `d[a + b] = …` is an error with hint `@ `). With `=` glued, `a[1 + 2 * 3]=value` runs a command `a[1` and ends in command not found, as in OSH (checked); a hint would be cheap | same |
| `break`, `continue`, `return` are keywords | Python keywords; misplaced ones are compile errors (checked) | same |
| More builtins shadow commands (`env append`) | xonsh's builtins and aliases shadow commands (decision 35). `env ls` and `/usr/bin/ls` bypass an alias (checked); there is no `command` or `builtin` (checked) | same; not documented |
| More keywords shadow commands (`command func`) | The keyword list is fixed by the spec (SPEC §2), the escape is `$ ` (`$ type ls`). Live issue: `type` is bash's builtin and Python's soft keyword (decision 87, PO) | same |
| Brace expansion is all or nothing | `{a,b}{` gives `a{ b{` and `{a,b}{1...3}` gives `a{1...3} b{1...3}` (checked), as bash. Decision 109: the PO accepts `bracex`'s differences from bash | differs, decided |
| `[[]` and `[]]` should be escaped | `echo [[]` is a no-match error and `echo []]` passes `[]]` through (checked; decision 32) | differs, harmless |
| `[[ -v a[1] ]]` | No `[[`, no arrays | construction |
| No splitting of arrays in `${undef:-"$@"}` | No `$@`; nothing is ever split (rule 4) | construction |
| Values carry types, not locations | Python's model; xoxo has no shell variables at all | construction |
| Indexed and associative arrays are distinct | `list` and `dict` | construction |
| Assignment builtins do not split or glob | `export`, `declare`, `local` do not exist (hints in the not-found line). `NAME=value` is never globbed (decision 45) | same |
| `lastpipe`: `echo hi \| read x` works | There is no `read` (checked: `read: command not found`). The "last stage runs in the shell" idea is the explicit `\|>` (value pipe); `x = $(cmd)` replaces `read` | same, by a different design |
| No Ctrl-Z on a pipeline (lastpipe cost) | `\|` stages are all processes, so they stay suspendable. Not checked: ^Z during the Python stage of `p \|> f` | not checked |
| `PIPESTATUS` only after a real pipeline | `$?` is set by every pipeline and by nothing else (decision 30); `.pipestatus` | same |
| Aliases expand only in `SimpleCommand` | Aliases are xonsh's, applied to argv at run time. Parsing never depends on them (rule 1), so `alias left='{'` cannot exist. This is the reason the `[open]` row of `differences_from_bash.md` (string alias read as xonsh) is the right interim: an xoxo-syntax alias would need a parse-time alias table, which is what OSH has and still lists exceptions for | same |
| Extglob is static (mksh): a variable holding a pattern is not a glob | Globs are active only when written unquoted in the source; substituted values match literally (SPEC §5.3). Checked: `p = "*"` then `echo @(p)` prints `*`, and `echo $(echo "*")` prints `*` | same |
| Completion: the shell quotes, plugins return values | `completion.quoting` quotes; carapace returns values; a hypothesis test round-trips every insertion through the compiler (A§13.6) | same |
| Simpler history substitution | No history expansion: `!!` is a literal word (`differences_from_bash.md`) | same, further |

## 4. `strict:all`, option by option

In the list the PO pasted, `strict_parse_utf8` and `strict_glob` carry an `X`. The list
does not say what it means; I read it as "not implemented in OSH yet" (not verified).
It does not change the xoxo side below.

| Option | xoxo | Status |
|---|---|---|
| `strict_parse_equals` (`=x`) | No `=` keyword | moot |
| `strict_parse_slice` | No `${a[@]::}` | moot |
| `strict_parse_utf8` | A source file with an invalid byte stops with a raw `UnicodeDecodeError` traceback from inside xoxo (checked with `xoxo bad.xo`) | **gap**, §6 #3 |
| `strict_arg_parse` | `cd /tmp /usr` fails with xonsh's message and status 1 (checked). Other builtins are xonsh's, not checked | met by xonsh |
| `strict_argv` (no empty argv) | `$ @([])` is "the command expands to no word" (checked). An empty string as the name (`e = ""` then `@(e) foo`) prints xonsh's `subprocess mode: command is empty` before xoxo's status-127 line (checked) | met, one leak, §6 #4 |
| `strict_arith` | No shell arithmetic | moot |
| `strict_array` | One value is one argument, a list is several (rule 4); `"@(list)"` is an error (decision 14) | moot |
| `strict_control_flow` | Python keywords; misplaced `break`, `return` are compile errors (checked) | moot |
| `strict_env_binding` | `NAME=v cmd` applies to commands; there are no shell functions to bind into. Not checked for xonsh callable aliases | moot |
| `strict_errexit` | See below | moot, differently |
| `strict_nameref` | No namerefs | moot |
| `strict_word_eval` | No slicing. Invalid UTF-8 in captured text is kept with `surrogateescape` (decision 27) rather than raising: a different choice from OSH's | moot |
| `strict_tilde` | `echo ~nosuchuser` prints `~nosuchuser` (checked): bash's behaviour, while `$UNSET` and a glob without match are errors | **gap**, §6 #1 |
| `strict_glob` | See `[[]` above | nothing to do |

**`strict_errexit`.** OSH needs it because errexit is a dynamic flag, switched off inside
`if`, `&&`, `||`, `!`, and the switch reaches the functions called from there, so their
failures are silently ignored. xoxo has no such flag. Failure checks are wrapped around
statements at compile time (A§9.5, `O.check`), so a called function keeps failing
whatever calls it. Checked: `def f(): $ false; print("after")`, then `if f(): …`, stops at
`$ false` with status 1. A Python call cannot be a non-last operand of `||` (error with the
hint `or`, checked). xoxo does keep bash's rule for U lists (a non-last operand is not
checked: `(false; echo in) || echo x` prints `in`, status 0, checked), but it is lexical,
so it never reaches called code.

Security angle: the same family, silent re-interpretation (OSH's "30-year-old security
problem": a value parsed as code), is closed in xoxo by rule 4 and the absence of shell
arithmetic. The gaps below are about robustness of messages, not about injection.

## 5. Choices that already correspond

- **Lexical modes** (SPEC §1 rule 1, A§7): the whole "Static Parsing Differences"
  section of OSH is the cost list of dynamic parsing. xoxo pays it up front, and also
  covers aliases (OSH cannot).
- **No re-interpretation of values** (rule 4) and **static globbing** (SPEC §5.3): the
  OSH "simple word evaluation" model, plus `@(list)` to splice.
- **A fixed keyword list** (SPEC §2) with an explicit escape (`$ `), where OSH
  gates keywords behind option groups.
- **A bounded look-ahead at statement start** (decision 16, A§7.3), with the same trade
  as OSH's "no spaces in LHS indices": a rule that stays decidable, an error with a hint
  when it does not apply.
- **Failures** (decision 18): `$(…)` raises `CommandError`, as YSH's `command_sub_errexit`;
  checks are static (§4).
- **`$?` and pipeline status** (decision 30).
- **The shell owns completion quoting** (A§13.6).
- **Errors that name the xoxo form** (A§11 "Bash forms"): OSH's error catalog does the
  same job with stable ids (`OILS-ERR-101`) and a page per error. xoxo has hint text
  only.
- **Unimplemented means error** (principle 5): the same reason as OSH's strict groups.

## 6. Candidates (for the PO; none is started)

| # | Change | Cost | OSH precedent |
|---|---|---|---|
| 1 | `~user` with an unknown user is an error, hint "quote or escape the `~`" (SPEC §5.1 says nothing today) | One rule in `runtime.expand`, one test | `strict_tilde` |
| 2 | An adjacent `$((` is a lexical error: "arithmetic is Python's: `@(…)`". `$(L)` is already a subshell (SPEC §4.4), so `$((cd d && cmd))` equals `$(cd d && cmd)` and nothing is lost. This replaces T15.0b's name heuristic with a rule on two characters | Scanner rule, `bash_forms` row | "`$((` always starts an arith sub" |
| 3 | An invalid-UTF-8 source file reports file, byte offset and message, no traceback | Small, in `xoxo FILE` and `source` | `strict_parse_utf8` |
| 4 | An empty string as command name gives xoxo's own error, not xonsh's line | Small, in the backend's start path | `strict_argv` |
| 5 | A `bash_forms` row for the extglob shape: hint `*.{py,md}`, or one glob per pattern, or `Path.glob` | One row | extglob entry |
| 6 | Say in `differences_from_bash.md`: bypass an alias or builtin with `env cmd` or the full path (no `command`, no `builtin`) | One table row | `env append` |
| 7 | Decide the default of the planned `pipefail` option on purpose: YSH has it on, OSH off for compatibility. xoxo has no compatibility reason for off | A decision, not code | YSH |
| 8 | Pin the "construction" and "same" rows of §3 as tests, so that they cannot regress silently | A short test module | `known-differences.md` itself |

Nothing to do: brace expansion's partial results (decision 109, PO), `[[]` handling,
alias semantics (the `[open]` interim is the better of the options).
