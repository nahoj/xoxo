# xonsh alignment, round 2: answers to the author's feedback

2026-11-17. Answers `NOTES/2026-11-17_xonsh-alignment-feedback.md`. The "décisions" part
is applied (decisions 41, 53–56 in `ARCHITECTURE.md` §17, `SPEC.md`, `XONSH.md`). This
note covers the points to discuss, plus two premises of the feedback that turned out
wrong when checked on xonsh 0.25 (`xonsh --no-rc -c …`).


## Author's answers (2026-11-17), applied

1. `~` after any `=`: yes (decision 59).
2. Prompt: `xoxo$ ` or similar (decision 60).
3. Decorator aliases: dropped, `@name text` is an error (decision 58).
4. Capture forms (decision 57), differing from §4 below: **`!(…)` is a `Job`, `![…]`
   a `Result`, `$[…]` an error**; flags add (lowercase) or remove (uppercase) streams
   from the form's default (`$(-eO …)` = stderr only).
5. Glued redirections: error (decision 61).

On `$FOO='bar' echo $FOO` printing `$FOO`: the prefix sets the child's environment,
while `$FOO` in the arguments is expanded before, in the shell, where `FOO` is unset
(xonsh leaves an unset `$FOO` as text). bash does the same (`FOO=bar echo "[$FOO]"`
prints `[]`); `$FOO='bar' sh -c 'echo $FOO'` prints `bar` in xonsh.


## 0. Checked on xonsh

| Feedback said | xonsh 0.25 does | Consequence |
|---|---|---|
| `$FOO=bar cmd`: xonsh doesn't do that, use `env` | `$FOO='bar' cmd` works and is documented (`docs/env.rst:67`, `docs/tutorial.rst:189`). The value is a Python expression, so `$FOO=bar cmd` is a `NameError`. | Decision 52 stays: `$NAME=… cmd` is an error with the hint `NAME=value cmd`. `XONSH.md` now shows the quoted form. |
| `#`: do like xonsh, not only at the start of a word | Comment only at the start of a word: `echo a#b c` prints `a#b c`. One quirk: `echo a;#c` runs a command `#c`. | Nothing to change (the author reached the same conclusion meanwhile). |
| `~`: surely not expanded anywhere? | Right: at the start of a word and after **any** `=`: `x=~/y` and `--prefix=~/y` are expanded, `a:~/v` is not. bash expands `x=~/y` (it looks like an assignment) but not `--prefix=~/y`; zsh neither. | Question below. |

**Question: `~` after `=`.** xoxo expands `~` at the start of a word and of a `NAME=`
prefix value. Copying xonsh's "after any `=`" would make `./configure --prefix=~/.local`
and `make DESTDIR=~/x` work. Risk: a program that wants a literal `~` after `=`. `~`
followed by something other than `/`, end of word, or a user name stays literal, so the
cases are rare. Lean: adopt, it is a superset of bash's rule.


## 1. Own runtime: are we fighting xonsh?

Not enough to justify one now. What running on xonsh costs today:

| Cost | Weight |
|---|---|
| ≈ 28 ms per command | execution speed is secondary (author) |
| ≈ 7 ms env snapshot per `$(…)` (`EnvPath.__eq__`) | fixable on xoxo's side (compare detyped values or a version counter) |
| Redirections xonsh refuses (decision 46), `2>&1` order (decision 28) | rare spellings |
| Private APIs (`_setup_controlling_terminal`, `run_subproc`'s redirect forms) | pinned version range and compat tests |
| Captures go through temp files (decision 2), to avoid xonsh's threadable/PTY guessing | **blocks streaming** (§4 below) |

What xonsh gives in return is most of a shell: job control and terminal hand-off, `cd`
and the other builtins, the typed `Env`, aliases, the commands cache. Rewriting that is
the bulk of a runtime.

The only cost that touches a target feature is streaming. It does not need a new
runtime: a capture can target a pipe instead of a temp file (xonsh opens redirect targets
by path, so `/dev/fd/N` for the write end of a pipe should work), with xoxo reading the
other end. That needs a small experiment when streaming is designed, not now.

Done in the docs: "until the own runtime" removed; `ARCHITECTURE.md` §20 says
"possibility, not a plan", and decisions 46 and 50 say "not planned".


## 2. Prompt symbol: `@$` or a single character?

The argument that matters is copy and paste, not length. xoxo's open forms make a
prompt-prefixed line valid input:

- `$ ls -la` copied from a xoxo transcript, or from **any bash doc**, runs as is (`$ ` is
  the U sigil, valid everywhere);
- `@ x + 1` from xonsh's docs runs as is (`@ ` is the P sigil).

With `@$ ` as the prompt, a line copied from the terminal no longer runs. Lean: keep `$`
as the symbol and tell xoxo apart elsewhere in the prompt (a `xo` segment, a colour;
starship has a shell indicator). If telling it apart at a glance matters more than
paste, `@$` is fine: it is two characters and reads as "both modes".


## 3. Decorators: needed? Why P?

Two different things share the `@name` spelling:

- **Python decorators** (`@functools.cache`, `@events.on_chdir`,
  `@aliases.register("x")` before a `def`): needed, mostly in `rc.xo`. They are P because
  what they decorate (`def`, `class`) is P. A Python decorator is always alone on its
  line.
- **xonsh's decorator aliases** (`@thread`, `@unthread`, `@error_raise`,
  `@error_ignore`, `@lines`, `@stream`, `@path`, `@paths`, `@json`, `@jsonl`, `@yaml`,
  `@toml`, `@xml`; `xonsh/aliases.py`): they change how a command is captured or
  converted. xoxo covers each of them otherwise: capture behaviour is fixed (no
  threadable guessing, decision 2), failures follow decision 18, conversions are value
  pipes (`|> json.loads`, `|> .splitlines()`, `|> Path`).

Proposal: no decorator aliases. `@name` followed by more text on the same line is never
a Python decorator, so it becomes an error with the value-pipe hint (`@json curl …` →
`curl … |> json.loads`), instead of decision 35's `$ @thread cmd`. That keeps `@name`
free if a xoxo meaning is ever needed.


## 4. Capture forms: `!(…)` with flags, and a known type per form

The feedback asks for: `?` → `!`; constant capture behaviour; a type known from the form
(`$(…): str`); a rethink of `?(L >)`; flags after the paren (`$(-eO …)`); and room for
streaming. One design that does all of it:

| Form | Captures | Type |
|---|---|---|
| `L`, `$ L` (statement, or P value where allowed) | nothing | value of `L` (a `Result` unless `L` ends in P) |
| `$(L)` | stdout | `str` |
| `$(-e L)`, `$(-oe L)` | stderr; stdout and stderr merged in order | `str` |
| `!(L)` | nothing | `Result` |
| `!(-o L)`, `!(-e L)`, `!(-oe L)` | `.out`; `.err`; both, separately | `Result` |
| `!(L &)`, `!(-o L &)` | as above | `Job` |

Rules:

- **The flags say what is captured.** `-o` stdout, `-e` stderr. Without flags, `$(`
  captures `o` and `!(` nothing. A flag word is `-` right after the paren, then letters,
  then whitespace. Any other letter is an error, which keeps room for later variants
  (bytes, lines, streaming), each with its own static type. A command name never starts
  with `-`, so nothing that works is taken.
  The author's variant (lowercase adds, uppercase removes: `$(-eO …)`) also works. The
  explicit set is simpler to read because a flag means the same thing in `$(` and `!(`:
  `$(-e make)` is "stderr" in both.
- **Constant behaviour, no capture by default for `!(`.** xonsh's `!(…)` captures, and
  `@thread`/`@unthread` and the threadable guess exist only because capturing breaks
  interactive programs (`vim`, `fzf`, `git commit`, `ssh`). Never capturing unless asked
  needs no guess. For xonsh users, reading `.out` on a `Result` that did not capture
  stdout raises an error with the hint `!(-o …)` instead of returning `None`, so the
  difference fails loudly.
- **One type per form.** `$(…)` must end in a U stage: `$(ls |> .splitlines())` becomes
  an error with the hint `$(ls) |> .splitlines()`, which reads the same. `!(…)` likewise
  always gives a `Result` (or a `Job` with `&`).
- **What goes away:** `?(…)`; target-less captures (`?(make >)`, `make 2> ?> …`) and the
  "one space truncates a file" family of decision 13; `?>` itself, since
  `!(-e make) |> .err.splitlines()` says the same with `|>`. `?` is then only a glob
  character in U.
- **`! p` and `! ( … )`** keep their meaning (negation, with a space), as `$ ` and `$(`
  already differ by a space.

**`Result` and `Job`: one type or two?** xonsh has one object that is both the running
process and its data: attribute access blocks until the end, and iteration streams.
The cost is that you can't tell from the code whether `p.out` waits, and `bool(p)` hides
a wait. Two types keep "running" and "finished" apart. `Job` holds the live streams and
`.wait() -> Result` (idempotent, so the data stays available after the end). `Result` is
plain immutable data with a static type. The overlap (`.cmd`, the status once done) is a
few fields. Lean: keep two.

**Streaming (target, not MVP).** The door that has to stay open: a captured stream must
be readable while the command runs. With this design it is a `Job` method, e.g.
`for line in !(-o tail -f log &).lines(): …`, or a later flag. It requires captures
through a pipe instead of a temp file (§1). Nothing above closes it: `$(…): str` waits
by definition, and the streaming value comes from `Job`, which already exists.

**Cost.** `?(…)` exists in M5 code (scanner, parser, completion contexts, tests), so it
becomes a rename to `!(…)`. Target-less captures (T6.8) and background `?(p &)` (T6.9)
are not built yet. Writing them directly in the new form is cheaper, which is why both
tasks wait for this decision. `SPEC.md` §4.1, §4.3, §7, §12, §14, decisions 13 and 18,
and `XONSH.md` §3 would change.


## 5. Glued redirections (`e>`, `o>`, `a>`, `err>`, `e>o`, …)

What other shells do:

| Shell | stderr redirection |
|---|---|
| bash, zsh, elvish | fd numbers: `2>`, `2>&1`, `&>` (bash, zsh) |
| YSH | bash's fd numbers, plus `redir >file { … }` blocks (Oils `ysh-io` doc) |
| fish | fd numbers; its old `^` shortcut for stderr was dropped |
| nushell | names: `o>`, `e>`, `o+e>`, `out>`, `err>`, and pipes `e>\|`, `o+e>\|` |
| xonsh | both: fd numbers and `e>`, `o>`, `a>`, `err>`, `all>`, `e>o` |

Only nushell and xonsh use names, with the same spellings, so "something similar but less
trappy" has no precedent to copy. Any name glued to `>` collides with the bash reading
"argument `e`, stdout to file". The one thing the names give that bash lacks is "pipe
stderr only" (nushell `e>|`). In xoxo that is `!(-e a).err |$ b` (§4), or a later
operator.

Lean: error now, as proposed in round 1 (a word that is exactly one of these names
followed by `>`, or `e>o`/`o>e`, gives an error with the bash spelling as hint). Revisit
only if stderr-only piping turns out to be common.


## Questions for the author

1. `~` after any `=` (§0): adopt?
2. Prompt (§2): `$` plus a distinguishing segment, or `@$`?
3. Decorator aliases (§3): drop, with `@name text` an error?
4. Capture forms (§4): adopt `!(…)` with flags, and which flag reading (explicit set,
   or add/remove)? T6.8 and T6.9 wait for this.
5. Glued redirections (§5): error now?
