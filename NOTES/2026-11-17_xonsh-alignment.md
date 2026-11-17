# Where xoxo could simply do what xonsh does

2026-11-17. Companion of `XONSH.md` (the full list of differences). Question asked: which
divergences from xonsh have no good reason, so that copying xonsh lowers the cost of
switching (or of implementing, since xonsh is the runtime)?

Already done as simple edits (see the diff): decision 51 (`CommandError` subclasses
`subprocess.CalledProcessError`), decision 52 (xonsh's `$[`, `![`, `!(`, `@$(` and
`$NAME=v cmd` become errors with hints; two of them silently ran something else), SPEC
§3.4 (a string in `@(…)` command position, as the implementation and xonsh already do).
Neither 51 nor 52 is implemented yet; they fit in the next review's fix task.

Below, the points that need a decision, most valuable first.


## 1. Top-level calls without `@ ` (decision 41, review A3) — recommend: adopt

The most frequent xonsh habit that breaks: `print(x)`, `len(l)`, `$PATH.append(p)`,
`os.chdir(d)`, `json.loads(s)` at the prompt. Also `@ x = 3; print(x)` fails, because
the statement after `;` is U again.

Rule from review A3, still lexical: *a default-U statement whose first word contains an
unquoted `(` not part of `$(` or `@(` is P.* The case is an error today, so nothing that
works changes meaning (principle 5 holds), and the completer still knows the mode from the
text. Cost: `ls(` gives a `NameError` instead of a syntax error; the "no sigil means U"
model gets a second exception after assignments, but both exceptions read the same way
("looks like Python at the start → Python").

Small bug seen while testing, independent of the decision: the error for `print(1)` at
the top level hints "quote it, or use `$(…)` or `@(…)`"; decision 41 says the hint is
`@ `. The hint should be `@ print(1)` when the `(` is in the first word of a statement.


## 2. `Result` attribute names — recommend: `.returncode` and `.pipestatus`

| xoxo | xonsh `CommandPipeline` | Python `CompletedProcess` / `CalledProcessError` | bash |
|---|---|---|---|
| `.rc` | `.returncode`, `.rtn` | `.returncode` | `$?` |
| `.rcs` | `.pipestatus` | – | `PIPESTATUS` |
| `.out`, `.err` | `.out`, `.err` | `.stdout`/`.output`, `.stderr` | – |

With decision 51, `CommandError` has `.returncode` anyway, so `e.returncode` and
`e.result.rc` would name the same number differently. Proposal: `.returncode` canonical,
`.rc` kept as the short alias for the prompt (`$?.rc`), `.rcs` renamed `.pipestatus` (no
alias: the xonsh and bash name are the same). About 15 uses in `src/`. Optional, cheap:
`.lines` (xonsh) as `out.splitlines()`.

Not recommended: making `Result == int` work as in xonsh. The `TypeError` is deliberate
(`$? == 0` is the bash reflex and would be wrong with a `Result` that is true on 0).


## 3. xonsh's glued redirections `e>`, `o>`, `a>`, `err>`, `out>`, `all>`, `e>o`, `o>e` — recommend: error

`cmd e> err.txt` reads, as in bash, as "argument `e`, stdout to `err.txt`": a xonsh user
loses stderr and gets a stray argument without any message. Proposal: a word that is
exactly one of these names directly followed by `>` (no space), or `e>o`/`o>e`/`e>&o`
forms, is an error with the bash spelling as hint. The only bash programs lost are
`echo e>f`-style commands, which nobody writes on purpose. Lexical, cheap; it bends rule
5 ("U reads like bash") for one rare spelling.


## 4. The spelling pass for `?(…)` and future sugar — recommend: reuse xonsh's spellings where the meaning matches

- `?(L)` is exactly xonsh's `![L]` (uncaptured, returns the object). `?(L &>)` is close to
  xonsh's `!(L)` (captures both streams). When the spelling pass happens, the options are:
  (a) keep `?(`, keep xonsh's forms reserved with hints (current state after 52);
  (b) add `!(L)` later as sugar for `?(L &>)`, same meaning as in xonsh (stripped `.out`
  aside), which is the form xonsh users reach for first. Not recommended: spelling xoxo's
  non-capturing `?(L)` as `!(L)`; same look, different capture, `.out` would be `None`.
- Splitting capture (post-MVP, "sugar later"): spell it `@$(…)` as xonsh does, rather
  than invent; it is reserved for that now.
- Word list / glob form in P (review A2 suggests `$[*.txt ~/x/{a,b}]`): `$[…]` means
  "run uncaptured" in xonsh, so reusing it for another meaning is the worst case for a
  xonsh user. xonsh already has a P-side glob literal: `` g`*.txt` `` (list of matches),
  and backquotes are free in Python and reserved in xoxo's U. Recommend `` g`…` `` (and
  maybe xonsh's `` p`…` `` for paths) for that form.
- Path literals `p"…"` in P: same as xonsh, cheap in the P rewrite (`Path(…)`); low
  priority.


## 5. Access to the environment object and the session — to decide

xonsh 0.25 documents `@.env` (the `Env`: `.swap()`, `.get()`, `in`, `.help()`), `@.imp`
(inline import), `@.lastcmd`; older code uses `${...}` and `__xonsh__.env`. xoxo has no
spelling; `__xonsh__.env.swap(…)` works only because `XSH.load` links `__xonsh__` and
`aliases` into `builtins`, which contradicts principle 3 ("no xonsh object reaches users")
without being documented.

Options:

- (a) Document `__xonsh__.env` as the way, accept the leak until the own runtime.
- (b) Give xoxo a session object of its own in the namespace (`xo.env`, `xo.swap(…)`,
  `xo.last`), backed by `Backend.env`; no xonsh spelling.
- (c) Support xonsh's conch: `@.` in P where an operand starts (invalid Python, so free),
  and `@.` at statement start means P (like a decorator `@name`). xoxo's own object behind
  it; `@.lastcmd` would be the last `Result`. Same spelling as xonsh, no new name to learn,
  but `@` then has four meanings (`@ `, `@(`, `@name`, `@.`) and one more at statement
  start.

Lean: (c) if `@.env.swap` is common in the author's xonsh code, otherwise (b). Either way
`${...}` stays unsupported (`${` is bash's `${NAME}`, and `${ L }` is planned).


## 6. Alias strings and `source` run in xonsh syntax — to document now, decide with the own runtime

`aliases["x"] = "…"` and `source file` go through xonsh's `Execer` (§10.6), so their text
follows xonsh's rules: Python escapes in quotes, `'$HOME'` expanded, `e>`, no `&&` in
Python context… A user who writes the alias body in xoxo syntax gets xonsh semantics.
Options: (a) document it (done in `XONSH.md` §9); (b) compile string aliases as xoxo (the
registry of decision 35, with the own runtime); (c) a `source` builtin for `.xo` files.
(a) now, (b)+(c) when builtins move behind the xoxo registry.


## 7. Small runtime conveniences xonsh users rely on — recommend: cheap ones yes

- `$LAST_RETURN_CODE`: xonsh updates it after each interactive command; prompt tools and
  xonsh prompt habits read it. Setting it in `Ops` where `$?` is set costs one line.
  Moderate value (starship is configured with `$?.rc` anyway).
- `$ARGS` for scripts (xonsh sets it next to `sys.argv`): cheap, but it exports a list to
  every child's environment, a xonsh quirk. Lean: no, `sys.argv` is enough.
- Which `$XONSH_*`/shell settings still apply: `XONSH.md` §9 lists the obvious ones
  (builtins' settings apply, REPL settings do not). A checked list, or warnings when
  `rc.xo` sets a known xonsh REPL variable that xoxo ignores (`$PROMPT`, `$AUTO_CD`,
  `$XONSH_SHOW_TRACEBACK`, `$COMPLETIONS_*`), would save debugging time. `$PROMPT` is the
  likely one: a warning "use `xoxo.config.prompt`" is cheap.


## Divergences checked and kept (no action)

Each has one of the reasons named in `XONSH.md`; listed so the review is visible.

| Divergence | Reason |
|---|---|
| Lexical modes, `$ `/`@ `, P in blocks | the reason the project exists |
| bash string rules (`'…'` literal, `"…"` with bash escapes, no `r`/`f`/`p` prefixes in U) | jq/awk/sed/regex arguments; xonsh's `'$HOME'` expansion is a known trap |
| `$UNSET` is an error (xonsh: left as text) | safety; `${X:-}` covers the optional case |
| Glob without match is an error (xonsh, bash: pattern passed) | safety; option planned |
| `$(…)` strips all trailing newlines (xonsh: one, and only on single-line output) | bash, and xonsh's rule is surprising |
| `$(…)` and `( … )` restore cwd/env (xonsh: `$(cd x)` changes cwd) | bash |
| `&&`/`\|\|` only; no `and`/`or` between commands | bash; keeps P and U apart |
| `NAME=v cmd` (xonsh: `$NAME=v cmd`) | bash; xonsh's form is now an error with a hint |
| Failure rules (decision 18) | close to xonsh already (prompt never shows an error by default in xonsh either; `$(…)` raises in both); the one difference, `test -f x && source x` at the end of a script, follows bash `set -e` |
| Signal status `128+n`, command not found 127 | bash; `$?` read by scripts and prompts |
| `2>&1` order on commands | xonsh's, forced by the runtime (decision 28) |
| No `e>` family | bash forms exist in both shells; see §3 for the error |
| Prompt: callable/starship, no `$PROMPT` fields | author's request (`NOTES/archives/architecture-input.md`); see §7 for a warning |
| History: ptk `FileHistory`, atuin | author (decision 5) |
| `rc.xo`, no xontribs, no `.xonshrc` | xonsh rc files are xonsh syntax |
| `Result == int` raises | deliberate (§2) |
| No help suffixes, macros, regex globs, `${expr}` | not needed; `${` belongs to bash forms |
