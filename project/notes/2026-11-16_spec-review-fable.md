# Review of SPEC.md draft 0.4

Reviewer: Claude (Fable 5.2), 2026-11-16.

Read: `SPEC.md` (all), `NOTES/archives/language.md`, `archives/architecture-input.md`,
`NOTES/2026-11-15_first_session.txt`, `NOTES/archives/xonsh-operator-precedence.md`,
`../xonsh/xonsh/procs/specs.py`, parts of `built_ins.py`, `procs/pipelines.py`,
`procs/proxies.py`, `environ.py` (xonsh at `b3c9e1e3`), and the precedence, pipes and
statement-nesting sections of `../coconut/DOCS.md`.

Run: a 40-line prototype of the lowering in Appendix A (Python 3.14.4), and a check that a
`ContextVar` is not inherited by a new thread. Nothing else was executed; statements about
xonsh come from reading its code, not from running it.

Severity: **blocker** = must be decided before the grammar or the lowering can be written;
**major** = wrong behaviour, a user-visible trap, or significant rework later; **minor**;
**nit**.


## Executive summary

1. **Rule 1 holds, with conditions.** The mode at an offset can be computed from the text
   before it by a lexer with a mode stack, without parsing Python. It needs four things
   pinned down (P1–P4) and has one real violation: `@@`/`$$` at the prompt (O-F).
2. **Where `&&`/`||` are legal is defined three incompatible ways** (grammar, §3.1 prose,
   §7). Resolve it together with OPEN-I/J: an operand followed by `&&`/`||` must end in a
   U stage; `@ X` is allowed only as the last operand (C1, O-IJ). Blocker for the grammar.
3. **OPEN-8 is not a detail**: it changes the lowering of every form. Recommendation in
   O-8: captures raise on a failed list; statements raise in scripts with bash's
   last-operand rule; interactive top-level statements never raise; command-not-found is a
   `Result` with status 127.
4. **`&` over a whole list cannot work with no-fork subshells**: the working directory is
   process-global and xonsh assumes the main thread. Restrict `&` to one pipeline in the
   MVP (R1).
5. **Three holes in the evaluation model**: the display rule contradicts its own example
   (C2); a newline inside `( … )` and `$(…)` has no defined meaning (G1); redirected groups
   have a destination for stdout only, none for stderr or stdin (G2).
6. **Eight constructs change meaning with one space.** In three of them the wrong reading
   can run without an error, and in two it truncates a file (`make >?> .out`, `ls ? > f`).
   See the table in P6. The spelling pass should remove `>` from the `Result` pipe.
7. **The largest daily frictions against bash are in "left out"**: no splitting capture
   (`kill $(pgrep x)` passes one argument), no glob or word list in P (`for f in *.txt`),
   `type ls` is a syntax error, a top-level call needs `@ ` (A1–A4).
8. **The lambda-based equivalents of §12 are observable**: `await`, `yield`, `:=` and
   class-scope names misbehave inside a function side or `$(…)`, and `x |> f` evaluates
   `f` before `x`, against "left to right" (C5, G4).
9. **On xonsh**: running, capturing stdout, stdin from a value and `&&`/`||` map directly.
   Hard: the dynamic destination, `2>` over every command, `.outerr`, and the claim about
   threads and asyncio tasks (R2–R5). Drop `.outerr` and that claim from the MVP.
10. **Good news for the implementation**: because value pipes sit exactly one level above
    `|`, P can be compiled by token rewriting plus the interpreter's own `ast.parse`. No
    Python grammar to write or maintain (Appendix A, verified).


## 1. Consistency

### C1 [blocker] Three definitions of where `&&`/`||` may appear

- §3.1 grammar: `list := expr ( ('&&' | '||') expr )*   # each expr starts with a U stage`
- §3.1 grammar, same block: `stage := … | '@ ' p_stage   # P, as an operand of && / ||`
- §3.1 prose: "`&&` and `||` exist only in a list: in P text they are a syntax error"
- §7: "**P text** … continues until `|$ `, `&&` or `||`, after which the text is U"

Problems:

- An operand `@ notify("built")` does not start with a U stage.
- `stage` is used in every position of a `chain`, so the grammar accepts `x |> @ f`.
- `'@ ' p_stage` stops at the bitwise-or level, but §7 says `@ X` is "the rest of the P
  text". `make && @ a if b else c` has two parses.
- §7 says P text is *ended* by `&&` and U follows; §3.1 says `&&` in P text is an *error*.
  Both are meant, in different contexts, but the context is never defined. Undecidable
  from the text: `@ rows |> json.dumps |$ jq . && echo ok` (a P statement that reached U
  through `|$ `).

Suggestion. Define a *list context*, opened by a U statement start, `$ `, `$(`, `?(`,
`${ ` and a group. `&&`/`||` are legal only when the innermost enclosing opener is a list
context and no bracket opened in P is pending. A statement that starts in P (`@ `,
keyword, assignment, block default) is never a list, even after `|$ `. Then write the
grammar as in O-IJ.

### C2 [major] The display rule contradicts its first example

§9.3: "A U statement (a `list`, whatever it contains) displays nothing." and, three lines
below, `ls |> .splitlines() |> len    # root is a value pipe ending in P: prints 30`.
By §2 ("A U statement is a `list`") that line is a U statement. §4.1 also says the value
of "`L` … as a statement" is "discarded".

Suggestion: "A statement displays its value when the value is not `None` and the root of
its expression is a P node or a value pipe whose last stage is P. Roots that display
nothing: a pipeline, a group, `&&`, `||`, `|$`, `p <| x`." Fix the first row of §4.1.

### C3 [minor] A capture cannot be "followed by whitespace"

§4.3: "A redirection operator with no target, followed by whitespace and then the end of
the pipeline". §4.3 and §14: `r = ?(make -j8 &>)`. No whitespace before `)`.

Suggestion: "followed, after optional whitespace, by a token that ends a pipeline".

### C4 [minor] The wiring table forgets `|$`

§3.3: "followed by `|>`: captured as text. Ending with `>` or `&>`: into the `Result`.
Otherwise the current destination." §8.3: "When the left side of `|$` is a pipeline, the
value is its captured stdout." The `x |$ p` row of §3.2 and the `x |$ p` row of §12
(`run(P, stdin=X)`) do not say it either.

### C5 [major] `x |> f` evaluates `f` first

§1: "Evaluation is eager and goes left to right". §12: `x |> f` is `f(X)` and `p |> f` is
`f(run(P, stdout=CAPTURE).wait().text())`. Python evaluates the callee before the
arguments, so `make |> undefined_name` raises `NameError` before `make` runs, while
`make |> undefined_name(it)` raises after it. By rule 7 the equivalent *is* the semantics.

Suggestion: `(lambda _v: (F)(_v))(X)`, or the walrus form of G4.

### C6 [minor] Smaller mismatches

| Where | Mismatch |
|---|---|
| §3.1 precedence 3: "`\|` `\|&` `\|>` `?>` `\|$` `<\|`: one level" | The grammar puts `\|`, `\|&` inside `pipeline`, tighter than `chain`; in P, `\|` is tighter than `\|>` (`p_stage`). Not observable, but the list and the grammar should say the same thing. |
| §3.4: "the value must be a list of strings" | §8.1 accepts a `str` for `@(X)` in any other word, and `ls \|$PAGER` (§3.2) accepts a string in command position. Use §8.1, require at least one word. |
| §12 `.text()`, `CAPTURE` | Not in §13 (`Result` has `.out`; streams are `"capture"`). Is `.text()` stripped by §8.2 and `.out` raw? Not said. |
| §12: `( L )` is `with subshell(): L` | A statement; groups occur inside expressions (`(cd a && make) && echo ok`, `if $ (…):`). Needs `subshell(lambda: L)`. The value of a group is never defined (presumably the value of its last list). |
| §4.1: "discarded; recorded as `$?`" vs §6.1: "the `Result` of the last command" | After `ls \|> len`, is `$?` the integer 30? Define `$?` as set by every pipeline when it ends, as in bash, and by nothing else. |
| §4.2: "`&` ends a statement" vs §4.1 `?(L &)` | `&` is absent from the grammar, and inside `?(` there is no statement. |
| §5.4 `<<<`: "followed by a newline" vs §8.3: "unless empty or already ending with one" | Define `<<< word` as `<\| value-of-word`. |
| Rule 3: "nothing can follow it" | `make && @ a() && b` (§7 ends `@ X` at `&&`). True again under O-IJ. |
| §7: "the `)` closing the enclosing `$(`, `?(`, `@(` or group" | `@(` cannot directly enclose a command. |
| §10: "the same trailing operators (except `\|`)" in P | The list includes `\|&`, `&&`, `\|\|`, which are not P operators. |
| §2: "a U form" counts as an effect | `$HOME`, `$?` have none; and a bare `$(make)` in a block silently discards the output. Say "`$ L` or `?(L)`"; make a bare `$(…)` statement an error with a hint. |
| §7: open forms "as the operand of `not`, `and`, `or` or a comparison" | Only the last operand works (`a and $ b and c` runs `b and c`). Say "the last operand". |
| §7 header list includes `with`, `for … in` | `with $ mktemp -d as tmp:` runs `mktemp -d as tmp`; `for x in $ ls:` iterates a `Result`. Both are only useful when `L` ends in P. Say so, or the examples will be copied wrongly. |


## 2. Ambiguity and parseability

### Is rule 1 achievable?

Yes. I looked for a position whose mode depends on text to its right or on a full Python
parse, and found only bounded lookahead:

| Case | Lookahead | Harm |
|---|---|---|
| `WORD = …` (OPEN-1): the first word is U until `=` is typed | one token | highlighting flips; the completer offers commands for the first word |
| a keyword prefix: `i`, `if`, `ifc`, `ifconfig` | none, but the mode flips U, P, U while typing | flicker; §11 must offer keywords in command position |
| `>` capture or redirection | one token | none |
| `(x, y) => e` | unbounded, inside P only | none for modes |

Everything else is decided by the previous token or the bracket stack: `$ ` and `@ ` as
operands, `@` as matrix multiplication, the header `:`, `&` in P, `|$ ` against `|$NAME`.
So the claim of §11 is sound. Rule 1 should be stated in its testable form: *the mode at
offset n is a function of `text[:n]` and of the file's default mode, computable by a
lexer with a mode stack, with the exceptions above.* That sentence is a property test for
the implementation.

It depends on P1–P4.

### P1 [major] "Starts with a Python keyword" is not a lexical definition

§2: "a Python keyword (list below) | P". Is the test on the whitespace-delimited word
(then `else:` and `try:` do not match), or on an identifier prefix (then `import-im6`,
`if-up`, `in.telnetd`, `type-check` are P)?

Suggestion: the statement is P when it starts with a keyword that is followed by
whitespace, `:`, `(` or the end of the line. `import-im6` and `in.telnetd` are then
commands. Also:

- `in`, `is`, `and`, `or`, `as` cannot start a statement. Listing them only turns `as -o
  x.o x.s` (GNU assembler) into a syntax error. Remove them.
- `type` (settled, but): `type ls` is typed far more often at a prompt than `type X = int`.
  Python decides soft keywords by lookahead and so can xoxo, lexically: `type` is P only
  when followed by `NAME =` or `NAME [`. This fights goal 1 for no gain. Note also that
  blocks are P by default, so the keyword list matters at top level only.

### P2 [major] The assignment rule needs a definition of "word"

§2: "A statement whose first whitespace-delimited word is followed by a standalone
assignment operator".

| Top-level input | Result under the draft |
|---|---|
| `x = 5` | P assignment |
| `x=5` | error ("use `$NAME = …`") |
| `x =5` | U: runs `x` with argument `=5` |
| `x= 5` | `env_assign` with an empty value, then command `5`; the grammar requires a `word`, so undefined |
| `d["a b"] = 1` | P if the word is lexed with U quoting; U if split on whitespace |
| `d[a + b] = 1` | U: runs the command `d[a` |
| `a, b = 1, 2` | U: runs the command `a,` |

The last two fail at run time with "command not found". Suggestions:

- lex the first word with U word rules, so quotes are respected;
- in a top-level U statement, a first word that ends with `,` or `:` or contains an
  unbalanced `[` is a compile error with the hint `@ `;
- define `NAME=` with an empty value, and `x =5`.

### P3 [major] Strings and f-strings inside P decide where P ends

The scanner must find `|$ `, `&&`, `||`, the header `:` and closing brackets in P text, so
it must lex Python strings exactly, including nested quotes in f-strings (PEP 701, Python
3.12+), while §6 says P is "the version of the running interpreter". Not stated: may
`$NAME`, `$(…)`, `|>` appear inside an f-string field (`f"{$HOME}/x"` works in xonsh)?

Suggestion: lex f-strings by the PEP 701 rules on every supported version; in the MVP a
replacement field is plain Python plus `$NAME`.

### P4 [minor] The header `:` rule

§7: "in the header of a compound statement: a `:` followed by whitespace or end of line".
It works (`http://localhost:8080/health:` ends at the last colon only). Missing:

- `\:` and quoting as the escape for an argument that ends with `:` (`if $ grep -q
  error: log:` splits after `error`).
- In P text of a header, the header colon is the first `:` at bracket depth 0 that is not
  a lambda's and not `:=`. Lexical, but say it.
- `[`, `{` are word characters in U, so "outside brackets opened in the region" (§7) means
  parentheses only in U. Say it.

### P5 [major] `&` followed by more text

§7 ends P text at "a `&` not followed by an operand". `ls |> len & echo hi` is then
`len & echo` followed by `hi`: a Python syntax error far from the cause. And
`make 2> &1` (a typo for `2>&1`; bash rejects it) is: capture stderr, run in the
background, then run the command `1`.

Suggestion: in a list context, a `&` followed on the same line by anything other than a
comment or `)` is an error with a hint ("use `;` or a new line after `&`").

### P6 [major] Meaning that depends on one space

| Pair | Reading A | Reading B | Wrong one fails loudly? |
|---|---|---|---|
| `@(x)` / `@ (x)` at top level | *runs* the value of `x` as a command | displays `x` | no |
| `$(make)` / `$ (make)` at top level | runs the *output* of `make` as a command | runs `make` in a subshell | usually |
| `ls \|$PAGER` / `ls \|$ PAGER` | stream pipe into `$PAGER` | captured, then stdin of the command `PAGER` | usually |
| `ls ?> f` / `ls ? > f` | apply `f` to the `Result` | glob `?`, **truncate file `f`** | only when no one-character file name exists |
| `make > ?> .out` / `make >?> .out` | capture, then `?>` | redirect to the file matched by `?`, then to the file `.out` (**both truncated**) | same |
| `2>&1` / `2> &1` | merge | capture, background, run `1` | yes (P5) |
| `${NAME}` / `${ NAME }` | variable | run the command `NAME` (post-MVP) | usually |
| `x = 5` / `x =5` | assignment | command | yes |

Each rule is defensible alone. Together they make "robustesse/sécurité" depend on
spaces. Suggestions:

- Spelling pass: no `>` in the `Result` pipe. `|?` fits the family (`|>` value to P,
  `|$ ` value to U, `|? ` `Result` to P) and rule 2. It would sit close to Coconut's
  `|?>` if none-aware pipes arrive later.
- `@(x)` alone as a top-level statement (no further word): error, "write `$ @(x)` to run
  it, `@ x` to display it".
- A capture directly followed by `?` or preceded by a glob `?`: error.

### P7 [minor] `it` outside its pipe

§6.2: "A P stage stops before a comparison … `if … else`" and "Elsewhere it is an ordinary
name." So `x |> it if it else []` is `(x |> it) if it else []`: the second and third `it`
are a global lookup, a `NameError` at best. In the other direction, `for it in items:
x |> f(it)` silently rebinds the loop variable.

Suggestion: compile error when `it` is read in an expression that contains a value pipe
but outside any function side; warning when a function side uses `it` and the enclosing
scope assigns `it`. Also: "starts with `.`" must be "`.` followed by an identifier"
(`x |> .5`, `x |> ...`).

### P8 [minor] `=>`

§6.3 is two lines. Missing: `() => e`; whether defaults, `*args`, annotations are
allowed (suggest: bare names only); the cover grammar (`(x, y)` is parsed as an expression
until `=>` is seen); and the typo `if n => 3:`, which is a lambda and always true.
Suggestion: an arrow lambda used directly as a condition, or as an operand of
`not`/`and`/`or`, is an error.

Note a difference from Coconut that the text hides: Coconut pipes capture a trailing
lambda (`a |> x => b` is `a |> (x => b)`, DOCS.md "Pipes"); xoxo requires parentheses.
Keep xoxo's rule (Appendix A depends on it), but do not say "as in Coconut" without it.

### P9 [minor] One-line blocks

§2: "such a clause belongs to the innermost one". It must be the innermost header *that
accepts the clause*: after `if a: for x in y: z()`, an `elif` can only belong to `if a`.
Also undefined: a line with several headers followed by an indented suite; and, at the
prompt, whether `if a: b()` runs on Enter or waits for a possible `else:` (the Python REPL
waits; say that xoxo runs it).

### What a parser needs

- **Lexer**: a mode stack (U, P, U-in-double-quotes, P-in-f-string), a bracket stack
  tagged with the opening mode, a "list context" flag per frame (C1), a "header pending"
  flag, the previous significant token (for `@`, `$ `, `&`), and whether whitespace
  preceded the current token (for `?>`). One token of lookahead after `>`, `2>`, `&>` and
  after the first word of a statement.
- **U parser**: plain recursive descent over `list`, `chain`, `pipeline`, `command`.
  Small.
- **P parser**: not needed (Appendix A). If a full Python grammar is written by hand
  instead, it must follow every Python version, including soft keywords and type
  parameters.
- **tree-sitter**: feasible, not cheap. It needs tree-sitter-python's grammar and
  indentation scanner, plus an external scanner for: the statement-start classification
  (zero-width marker token after lookahead), U words with context-dependent terminators
  (the header `:` as a token valid only in header states), target-less redirections, and
  whitespace-before for `?>`. A mid-file `@@`/`$$` must live in scanner state and
  invalidates incremental reuse after it; one more reason for O-F. Write the hand lexer
  first; it is what completion needs. Derive the tree-sitter grammar later for
  highlighting.

### Incomplete input

§10 gives continuation rules but not the function the REPL needs. Specify
`status(text) -> complete | incomplete | invalid`:

- incomplete: unclosed quote, bracket, `$(`, `?(`, `@(`, group; trailing `|`, `|&`,
  `|>`, `?>`, `|$`, `<|`, `&&`, `||`, backslash; a compound header whose suite is empty; a
  decorator line; inside a multi-line block until a blank line;
- complete: a one-line compound statement; a trailing capture; a trailing `&`.

For completion, the context is computed from the prefix up to the cursor only, which rule
1 permits. The lexer should emit what xonsh's `CompletionContext` holds (command words,
argument index, prefix, or a Python context), so the existing completers are reused.
Words containing `@(…)` or `$(…)` cannot be expanded without running code: specify that
external completers receive a placeholder for them.

§11 lacks rows for: a redirection target (paths); an `env_assign` value; the command
after `NAME=v `; after `!`; inside quotes; `$NAME` inside double quotes; `${`; `~user`;
keywords and `$ `/`@ ` at statement start; the first word in a block (Python names,
keywords, `$ `); `it.` after a U stage (`str`, like `|> .`); `?(…).` and `$?.`
(`Result`); `$(…).` (`str` when `L` ends in U).


## 3. Gaps

### G1 [major] Newline inside `( … )`, `$(…)`, `?(…)`

§10: "U text continues on the next line … inside an unclosed … `$(`, `?(`, `@(` or
group." §3.1: `group := '(' list ( ';' list )* ')'`; `$(L)` holds one list. So in

```
(cd build
 make)
```

the newline is either whitespace (`cd build make`) or undefined. Bash separates.
Suggestion: inside a group, `$(` and `?(`, a newline is `;`, except after a trailing
operator or backslash; and `$(a; b)` is allowed, as in a group.

### G2 [major] stderr and stdin of a group

§3.3 defines one current destination, "where the stdout of commands goes". But
`group := '(' … ')' redirect*` accepts `( L ) 2> err.log`, `( L ) &> build.log`,
`( L ) < file`, and §4.3 allows a capture `( L ) 2>`. Each needs a dynamically scoped
stderr (and stdin) with the same rules, including `sys.stderr`.

Suggestion: define the current destination as a triple, or restrict group redirections
to `>`, `>>` in the MVP and say so.

### G3 [major] Failure cases other than exit status

Undefined: command not found (bash: status 127; xonsh: prints, `returncode` 1; Python:
exception); a redirection target that cannot be opened; which errors are compile-time
(§2 says "compile error" once) and whether a compile error anywhere prevents the whole
file from running (Python: yes; bash: no). The exception types (`CommandError` is the
only one named). See O-8.

### G4 [major] `await`, `yield`, `:=`, class scope: consequences of the lambdas in §12

`x |> g(it)` is `(lambda it: g(it))(X)` and `$(L)` is `capture(lambda: L)`. Therefore:

- `data |> await parse(it)` in an `async def`: `SyntaxError`.
- `x |> (yield it)`: the lambda becomes a generator function; the stage value is a
  generator object, silently.
- `ls |> .splitlines() |> (files := it)`: binds a local of the lambda. This is the
  natural way to *end* a line with a binding, which goal 1 wants, and it does nothing.
- In a class body, `root = $(ls @(d))` cannot see the class attribute `d`.

Suggestion: lower a function side without a lambda where Python allows it,
`(_it1 := X, g(_it1))[-1]` with a fresh name substituted for each free `it`; keep the
lambda only where a walrus is illegal (comprehension iterables, class-body
comprehensions). In the MVP, at least make `await`, `yield` and `:=` in a function side
or in `$(…)` compile errors instead of silent misbehaviour. Coconut solved the same
problem with special forms (`x |> await`, `x |> (name := .)`).

§13 says jobs are awaitable but every form waits synchronously, so `$ make` inside a
coroutine blocks the event loop. State it, and show the idiom that works:
`r = await ?(make -j8 &> &)`. Top-level `await` at the prompt: say unsupported.

### G5 [major] Double quotes: lone `$`, values that are lists

- §5.1: "`$` followed by anything else (whitespace, end of word) is an error". Applied
  inside double quotes this rejects `grep "foo$" f` and `awk "{print $1}"`. §5.2 says
  double quotes "follow bash", where a `$` not followed by a name, `{`, `(` or `?` is
  literal. Say that it is literal inside double quotes.
- `"items: @(lst)"`: conversion inside quotes is not specified. Suggest: scalars of §8.1
  only; an iterable is an error.
- `${NAME:-default}`: what `default` may contain (spaces, `}`, `$(…)`) is not specified.
  Suggest literal text without whitespace or `}` in the MVP.

### G6 [minor] Bare-word backslash and the stated goal

language.md: "si possible, \ sans quotes dans les parties unix". §5.1 takes bash's rule
(`\c` is `c`), so `rg \bfoo\b src` searches for `bfoob`. The rule already chosen for
double quotes ("any other backslash is kept literally") can be extended to bare words: a
backslash escapes only characters that are special in U (whitespace, quotes, `$ @ ; & |
< > ( ) * ? [ ] { } ~ # ! \`) and is kept before anything else. Then `rg \bfoo\b src`,
`grep -E \d+\.\d+` and `find -name \*.py` all work unquoted. The cost is `echo \a` giving
`\a` instead of `a`, which nothing relies on.

### G7 [minor] String prefixes glued to a word

§5.2: "no `r'…'`". In U, `echo f"{x}"` is the bare text `f` followed by a string: it
prints `f{x}`. xonsh users will type it (xonsh accepts f-strings in subprocess mode).
Suggestion: a bare word that consists of `f`, `r`, `b`, `u` or a pair of them, directly
followed by a quote, is an error with the hint `@(f"…")`.

### G8 [minor] Globbing

- Define by reference: "as `glob.glob(pattern, recursive=True)` of Python, plus:" sorted
  results, `[!x]`, a trailing `/`, no extended globs. Substituted values are escaped with
  `glob.escape`.
- An unmatched `[` or `]` is literal (`[ -f x ]` must not be "a glob in command
  position"). Is `[]` literal (`jq .[]`)?
- "A pattern with no match is an error" (settled) makes `curl https://x/api?a=1` and `pip
  install pkg[extra]` errors, as in zsh. Zsh needed `url-quote-magic` for the first. At
  least exempt a word that contains `://`.
- Brace expansion "on the source text": say that commas inside quotes, `$(…)`, `@(…)`
  and `${…}` do not count.
- `foo@([])bar` produces no word. Say it.

### G9 [minor] Environment

- In U, `$NAME` is "a string" while in P `$PATH` is a list: say that U uses the detyped
  value, the string a child process would see. Then `ls $PATH` is one argument and
  `ls @($PATH)` several; say that too.
- There is no public name for the environment mapping (`"X" in env`, `env.get`, iterate).
  §12 uses `env` provisionally and §6.4 rules out `${expr}`.
- `A=1 B=$A cmd`: does `B` see `A`? `NAME=v` before a group or before a callable alias?
- No positional parameters (`$1`, `$@` are errors by §5.1): say where a script reads its
  arguments.
- Every variable is exported, there is no `local`. Say it. An `export` alias costs
  nothing and catches `export FOO=bar`.

### G10 [minor] Captures

- `r = ?(make 2> && make install 2>)`: the first capture is an error ("before `&&`"),
  although `r` is the first `Result` when `make` fails. Allow a capture on every pipeline
  of a list whose value is delivered.
- `2>` has pipeline scope without a target and command scope with one (§4.3, last
  paragraph). It is stated; it will still surprise. Put it in the table.
- Are `.out`, `.err` stripped (§8.2) or raw? Decoding errors on binary output? Is there a
  bytes accessor?
- Signals: is `.rc` negative (Python) or 128+n (bash)?

### G11 [minor] Subshell contents

§4.4 restores "the working directory, the environment variables and the directory
stack". Not restored and not mentioned: umask (`(umask 077 && touch secret)` leaks it;
cheap to add), aliases, `$?`. `exit` "leaves the subshell": is `sys.exit()` in a P stage
the same? What if the saved directory no longer exists at restore time?

`?(L)` is not a subshell and `$(L)` is. `ok = ?(cd x && test -f y)` moves the shell;
`$(cd x && …)` does not. Defensible, but two forms that differ by a sigil differ in
isolation: say it next to the table of §4.1.

### G12 [minor] Other

- `$(sleep 100 &)`: when does the capture end, at the end of the evaluation of `L` or at
  end-of-file on the buffer (bash blocks)? Suggest the former.
- §3.3: "Whether a command is started before the words of the following commands are
  expanded is unspecified." Specify instead: all words of a pipeline are expanded, left
  to right, before any command starts. Both runtimes of §13 can do it, and `a | b $(c)`
  becomes deterministic.
- `p <| x`: are the words of `p` expanded before `x` is evaluated? Suggest: words of
  `p`, then `x`, then start.
- `$(a && b |> int)` is a `str` when `a` fails and an `int` otherwise (`capture` tests
  `isinstance(value, Result)` at run time). With O-8 a failed list raises and the type is
  stable; without it, this is a trap.
- §8.3 adds a newline to a `str` sent to stdin: `@ token |$ sha256sum` hashes
  `token + "\n"`. Keep the rule, document `bytes` as the exact form next to it.
- §8.1: `bool` is an `int`, so `--flag=@(ok)` passes `True`. Make `bool` an error.
- `@ foo(); bar()` at top level: `bar()` is U again. Correct by §2, worth one example.
- `!cmd` without a space; `$((1+2))` (it is `$(` and a group running `1+2`): give hints.
- "A xoxo program is a Python program with two additions" (§1): not quite; the no-effect
  rule rejects valid Python (`x.attr`, `a == b`, `@ decorator` with a space). Say
  "except".


## 4. Goals

What serves them: appending `|> …`, `?> …`, `2>`, `&& …`, `<| x` to a command already
typed; no word splitting; unset variables and unmatched globs as errors; modes known from
the prefix; typed completion after `|> .` and `?> .`. The design is clearly better than
xonsh on "articulation sans ambiguïté".

Where it fights them:

### A1 [major] No splitting capture

§4.1: "Captured text is one argument." `kill $(pgrep foo)` passes `"123\n456"`;
`git add $(git diff --name-only)` passes one path with newlines; with empty output the
command receives one empty argument instead of none. The spec's answer, `rm $(fd -e pyc
|> .splitlines())`, costs 17 characters on the most common use of `$(…)` in a word. This
is the first thing a bash user hits, and language.md's inherited aim is "without making
it less productive than regular shell". `@$(…)` and a `lines` helper are in "left out".

Suggestion: a line-splitting capture in the MVP, decided together with OPEN-M (O-M).

### A2 [major] No glob or word list in P

`for f in *.txt:` is P and a syntax error. The alternatives are `Path(".").glob("*.txt")`
or `$(ls *.txt |> .splitlines())`. "a `glob()` helper or word-list form for P" is in
"left out", yet looping over files is the main reason to open a block in a shell.

Suggestion: one P form that expands U words to a `list[str]` without running anything
(braces, tilde, variables, globs), for example `$[*.txt ~/x/{a,b}]`. That spelling is
free only if xonsh's `$[…]` does not come back (§6.4).

### A3 [minor] Top-level calls need `@ `

`print(x)`, `os.chdir(d)`, `$PATH.append(p)` at top level are U and fail on "`(` inside a
word is an error". That error space is free. A third statement-start rule in the spirit
of OPEN-1, still lexical: *if the first word of a default-U statement contains an
unquoted `(` that is not part of `$(` or `@(`, the statement is P.* The most common
top-level Python statement then needs no marker and no going back. Cost: `ls(` gives a
`NameError` instead of a syntax error, and the "no sigil means U" model gets a second
exception after assignments.

### A4 [minor] Places that force going back

| Typed | Then wanted | Must go back to |
|---|---|---|
| `git rev-parse HEAD` | bind the value | the start, to add `x = $(` (unless `\|> (x := it)` works, G4) |
| `    make -j8` in a block | run it | the start of the line, for `$ ` |
| `if $ whoami` | compare | the `$ `, to make it `$(whoami) ==`; or append `\|> it == "root"` |
| `type ls`, `as …` | run it | the start, for `$ ` (P1) |
| `len(x)` at top level | evaluate it | the start, for `@ ` (A3) |

### A5 [major] `@@`/`$$` at the prompt

See O-F. It is the one place where the mode of a line depends on state that is not in the
line: a history entry, a pasted snippet or a completion request means something different
according to an earlier directive.

### A6 [minor] `|$` with a pipeline on the left

§3.2: "`x |$ p` | any, U". `cat img.png |$ convert - out.jpg` is accepted, buffers
everything, decodes and re-encodes it, and corrupts the data; the user meant `|`.
Suggestion: a syntactic pipeline directly on the left of `|$ ` is an error.


## 5. Open decisions

| Tag | Recommendation |
|---|---|
| OPEN-A | Whole list. Agreed. |
| OPEN-B | Bash's. Agreed. |
| OPEN-H | Coconut's level. Agreed; it is also what makes Appendix A possible. |
| OPEN-I, OPEN-J | One rule for both, below. |
| OPEN-K | Keep `?(L)` and target-less captures, with fixes; respell `?>`; drop `.outerr`. |
| OPEN-G | One level, left associative; make `a <\| b <\| c` an error. |
| OPEN-E | As stated, plus G5, G6, G7. |
| OPEN-F | Top level only, and further: once, at the top of a file; not at the prompt. |
| OPEN-M | `$=NAME` (zsh's spelling), decided with a splitting capture. |
| OPEN-1 | Yes, with P2. Consider A3. |
| OPEN-5 | No shorthand. Agreed. |
| OPEN-8 | Below. |

**O-A.** The delimited forms have a closer, so anything else would be odd, and `$ ` "extends
as far as it can". State one consequence: `x and $ a && b` is `x and (a && b)`.

**O-B.** §14 contains the argument: `test -d build || mkdir build && cd build`. With
Python's levels it is `test || (mkdir && cd)` and `cd` is skipped when the directory
exists, silently, on a line pasted from any README. Rule 5 decides.

**O-H.** Looser levels break `ls |> len > 3`. The traps that remain are P7 (`it` after
the stage ended) and the need for parentheses around lambdas and conditionals; both get
compile errors. Implementation argument: only "directly above `|`" lets `|>` be rewritten
to a `|`-chain and parsed by Python itself.

**O-IJ.** The draft makes `make && @ notify("built") && echo done` skip `echo done`
whenever `notify` returns `None`. The same happens without `@ `:
`curl … |> save && echo saved`. Rule:

- an operand followed by `&&` or `||` must end in a U stage (pipeline, `x |$ p`,
  `p <| x`); otherwise compile error, with the hint `if`/`and`;
- the last operand may end in P: its value is returned, never tested;
- `@ X` is allowed only as the last operand, and then extends to the end as in §7.

`&&`/`||` then test `Result`s only and OPEN-I disappears. `make && @ notify("built")` and
`$(cd d && git rev-parse HEAD |> .strip())` still work. Rule 3 ("nothing can follow it")
becomes true. The second reading in the OPEN-J row (`@ X` as a command given by value)
duplicates `@(X) …` and should be dropped.

```
list    := operand ( ('&&' | '||') operand )* [ ('&&' | '||') '@ ' p_expr ]
operand := chain                 # starts in U; must end in U unless it is the last
```

**O-K.**
- `?(L)`: keep. It mirrors `$(L)`, and `?` meaning "a `Result`" is a good rule 2.
- `?>`: keep the operator, change the spelling (P6).
- Target-less captures: keep; it is the idea from language.md, it is appended at the
  right end, and at statement level it is already an error. Fix C3, G10, P5. An
  alternative for the spelling pass is an explicit target, `2>?` ("redirect into the
  `Result`"), which removes the lookahead and the scope asymmetry.
- `.outerr`: drop from the MVP (R4). `&>` then means `> 2>`.

**O-G.** `(f <| g) <| x` is `f(g)(x)`, which nobody wants, and `p <| q <| x` is an error
in either associativity. Make a chained `<|` a compile error ("write `x |> g |> f`");
keep `<|` then `|>` (`jq . <| data |> json.loads`). `<|` earns its place in U: it adds
stdin to a command already typed. The whitespace rules for `|$ ` and `?>` are acceptable
because the wrong reading of `|$X` is an unset variable, hence an error; `?>` is P6.

**O-E.** Agreed: programs passed as arguments decide. Add: a lone `$` is literal inside
double quotes (G5); the double-quote backslash rule extended to bare words (G6); a string
prefix glued to a quote is an error (G7). Triple quotes change `'''x'''` (bash: `x`
between two empty strings; same result) and `''''` (differs); note it.

**O-F.** "Top level only" is right but not enough. With a directive that can appear
anywhere and be undone by `$$`, the mode of line 400 depends on lines 1–399, a
tree-sitter scanner must carry state across statements, and at the prompt the mode is
session state, against rule 1 ("never depends on runtime state"). Recommendation: `@@`
only as the first statement of a file, no `$$`, nothing at the prompt. A file is then
U-default or P-default as a whole and rule 1 holds per file. At the prompt, typing `@ `
is two keys.

**O-M.** Two needs with one concept, "split into arguments": a variable holding a command
line, and captured output (A1). zsh already spells the first `$=EDITOR file`; `$=` is
free here (§5.1 makes `$` followed by anything else an error). Proposal: `$=NAME` is
`@(shlex.split($NAME))`; `$=(L)` is `$(L |> .splitlines())`, one argument per line, none
for empty output. xonsh's `@$(…)` is the other candidate, but it makes `@` special in a
second form and `user@$HOST` then needs a rule.

**O-1.** Yes. The alternative, `@ x = 5` for every assignment at the prompt, is
unacceptable. Needs P2.

**O-5.** `user@host`, `@scope/pkg`, `git@github.com:…`, `HEAD@{1}`, `-d @file` are worth
more than two characters.

**O-8.** The draft has forms whose purpose is to look at the status (`?(…)`, `$ L` as a
value, `?>`, `&&`, `||`, `!`), and forms that hide it. Use that:

1. *Never raise*: `?(…)`, `$ L` as a value, `?>`, `! p`, every operand of `&&`/`||`
   except the last.
2. *Always raise `CommandError`, at the prompt too*: `$(L)` when the value of `L` is a
   failed `Result`; a pipeline on the left of `|>` when it fails (and of `|$ `, if A6 is
   not taken). The status is invisible
   there, and returning the partial text of a failed command is the bash behaviour this
   project exists to avoid. Opting out is local: `$(grep foo f || true)`, or `?>` with a
   capture. The spec's own example `$(git symbolic-ref … || git rev-parse …)` keeps
   working, since the first failure is consumed by `||`.
3. *Statements in scripts, functions and blocks*: raise when the failed pipeline is the
   last operand of the list, bash's `set -e` rule, so `test -f x && source x` does not
   abort. It is static: lower `a && b` to `A and check(B)`. xonsh's rule (last pipeline
   executed) aborts that line, and it is among the most common shell idioms.
4. *Top-level statements at the prompt*: never raise; set `$?`. The statement is over
   anyway; a traceback for `ls nonexistent` is noise. With `false; echo hi` the second
   statement runs, as in bash.
5. *Command not found*: a `Result` with status 127 and a message on stderr. `foo ||
   fallback` then works as in bash, and rules 2 and 3 still stop a script.
6. *Expansion errors* (unset variable, unmatched glob, bad conversion, redirection target
   that cannot be opened): exceptions, always; they happen before the command exists.


## 6. Implementability on the xonsh runtime

What maps directly (read in `specs.py`):

- `p` without capture, with a `Result`: `run_subproc(cmds, captured="hiddenobject")`
  returns the `CommandPipeline`; with `$XONSH_CAPTURE_ALWAYS` false (the default) the last
  command is a plain `Popen` that inherits the terminal (`_last_spec_update_threading`,
  `_last_spec_update_captured`, specs.py:1062–1099). Check this path first: with
  `captured="object"` or capture-always, xonsh decides between threads and PTYs with
  `commands_cache.predict_threadable`, which is the kind of runtime guess xoxo wants out.
- `p |> f`: `captured="stdout"`; `.rcs` is `pipestatus`; `NAME=v cmd` is the `envs`
  argument; redirections are tuples inside a command (`resolve_redirects`), so a value
  `">"` coming from `@(x)` is not re-interpreted: rule 4 holds.
- `&&`, `||`, `!`: Python on a small `Result` class built from the pipeline after `end()`.
  Do not expose `CommandPipeline` (its `__eq__` compares with `int` and `str`).
- Calling `run_subproc` directly skips the raising helpers of `built_ins.py`
  (`_check_subproc_helper_raise`, `subproc_check_boolop`), but `CommandPipeline.end()`
  still raises when the user sets `$XONSH_SUBPROC_CMD_RAISE_ERROR`
  (pipelines.py:890–925). Neutralize it per spec.
- Stdin from a value: no API. Prepend a callable stage that writes the value (xonsh
  accepts a callable as a command and runs it in a `ProcProxyThread`), or use a temporary
  file and a `<` tuple.
- Command not found: xonsh prints the exception and returns a pipeline whose `proc` is
  `None` and whose `returncode` is 1 (pipelines.py:197–209, 1021–1040). Status 127 (O-8)
  needs a check before or after.

### R1 [blocker] `L &` "evaluated as a whole in the background"

§4.2. For `a && b &` or `(cd build && make) &` this means running lowered Python in a
thread. Bash forks. Without a fork:

- the working directory is per process: a background `(cd build && make)` moves the
  foreground shell, and `subshell()` restores it at an arbitrary moment;
- xonsh supports `&` only on the last pipeline (`specs[i].background = True`,
  specs.py:1294) and guards signals, terminal control and process groups with
  `on_main_thread()` (jobs.py, posix.py, pipelines.py:186);
- `$?` and `XSH.lastcmd` are globals.

Suggestion: in the MVP, `&` applies to a statement that is one pipeline with external
commands only, and to `?(p &)`. `a && b &` and `( … ) &` are compile errors. Later, a
real child process (`xoxo -c`).

### R2 [major] The current destination

§3.3, §12: "`destination` sets the current destination in a `ContextVar`. `sys.stdout` is
replaced once by a proxy".

- xonsh has no destination: an uncaptured last command inherits file descriptor 1
  (`_update_last_spec` returns early). xoxo must give every `run` a stdout, either by
  setting `spec.stdout` between `cmds_to_specs` and `_run_specs` (internal API) or by
  using a file-backed buffer and an ordinary `>>` tuple.
- `$(a && b)` is two pipelines writing to one buffer, so a buffer must be something a
  child can write to: a temporary file, or a pipe with a reader thread. With a pipe, a
  background job or a daemon that keeps the write end open blocks the capture (G12).
- xonsh swaps `sys.stdout` itself: `xt.redirect_stdout(STDOUT_DISPATCHER)` while a
  threaded callable alias runs (proxies.py:455–460), with a dispatcher whose default was
  bound at import. During that time a `print` in another thread bypasses xoxo's proxy.
- A `ContextVar` is not inherited by a new thread (checked on 3.14.4, default build).
  Callable aliases run in `ProcProxyThread`s, so a command or a `print` executed by an
  alias inside `$(…)` sees the default destination unless xoxo wraps every alias.

Suggestion: keep "dynamically scoped" in §3.3; move the `ContextVar` and "keeps `print`
correct across threads and asyncio tasks" out of the normative text. The MVP can
implement a destination by swapping file descriptor 1 for the dynamic extent (`os.dup2`,
as bash does for its builtins), which covers children, `print` and aliases at once, is
single-threaded, and is enough once R1 is restricted.

### R3 [major] `2>` over every command

§4.3: "`2>` | stderr of every command of the pipeline". xonsh captures stderr of the last
command only, and only with `captured="object"`, which also captures stdout
(`_make_last_spec_captured`). There is no "stderr only, stdout inherited". Options: one
temporary file and a `2>>` tuple on every command (simple, public shape of `cmds`), or
patched specs and a reader thread (internal API). Both work; neither is a `run_subproc`
argument.

### R4 [major] `.outerr`

"both streams interleaved in the order they were read" needs two pipes, one `select`
loop and per-chunk ordering, next to xonsh's own reader threads. Nothing in xonsh helps.
Drop it from the MVP; a user who wants the interleaved text writes `2>&1 >`.

### R5 [major] Two front ends, one `XSH.execer`

The plan of the first session is to subclass `Execer`. `XSH.execer` is a singleton used
by `source`, xontrib loading, `.xsh` imports, the rc file and `ExecAlias` (aliases.py:729:
string aliases that contain shell operators are compiled by the current execer).
Installing xoxo's execer makes every xontrib and `~/.xonshrc` parse as xoxo. The package
needs both parsers and a routing rule (by file extension; prompt input is xoxo), and a
decision for `ExecAlias` bodies. Related: xonsh's decorator aliases (`@thread`,
`@error_ignore`) are words starting with `@`; at statement start §2 reads `@name` as a
Python decorator, so they need `$ @thread cmd`.

### R6 [minor] Subshell

Feasible: `os.getcwd()`, a snapshot of `XSH.env`, `xonsh.dirstack.DIRSTACK`
(module global). Details: restoring with `os.chdir` does not fire `on_chdir`, so xontribs
that load state on `cd` inside the subshell are not told about the way back; `exit` sets
`XSH.exit` and `run_subproc` raises `SystemExit` (specs.py:1381–1396), so `subshell()`
must catch it and clear the flag; `$UPDATE_OS_ENVIRON` and the cached `detype()` must
follow the restore.

### R7 [minor] `Job`

`run(…) -> Job` then `.wait()` is one call in xonsh (`_run_specs` starts and ends). Since
the language always waits at once, lower `p` to a single runtime call and keep `Job` for
`&` only. `await job` is `loop.run_in_executor(None, pipeline.end)`. Pin
`$XONSH_SUBPROC_OUTPUT_FORMAT`, `$THREAD_SUBPROCS` and `$XONSH_CAPTURE_ALWAYS` inside
`run`: they change what a capture returns.


## Appendix A. Compiling P without a Python parser

Verified with a prototype on Python 3.14.4.

1. The mode lexer replaces each U form in P text (`$(…)`, `?(…)`, an open `$ L`, `$NAME`,
   `$?`) with a placeholder name, and lowers the U form separately.
2. Token rewrites in P text: `a |> b` to `a | __P__ | b` (likewise `?>`, `<|`, with
   their own sentinels); a stage starting with `.name` to `__it__.name`;
   `x => e` and `(x, y) => e` to `lambda x: e`, `lambda x, y: e`.
3. `ast.parse` of the running interpreter.
4. AST pass: flatten the left spine of each `|` chain, split it at sentinels, build the
   pipe calls, resolve free `it`, substitute the placeholders.

Because value pipes are exactly one level above `|`, step 4 gives the grouping of the
spec for every case tried:

```
a | b |> f | g |> h     PIPE[a | b ; f | g ; h]
a < b |> f              CMP(a, PIPE[b ; f])
x |> len > 3            CMP(PIPE[x ; len], 3)
x |> it == 'root'       CMP(PIPE[x ; it], 'root')
not x |> f              NOT(PIPE[x ; f])
x |> f if c else g      IF(PIPE[x ; f] ? c : g)
lambda: x |> f          LAMBDA(PIPE[x ; f])
x |> f and y |> g       AND(PIPE[x ; f], PIPE[y ; g])
```

`x |> y => y + 1` becomes `x | __P__ | lambda y: y + 1`, a Python syntax error: the
spec's rule that a lambda stage needs parentheses comes for free. P is then "the Python
of the running interpreter" by construction, and new Python syntax needs no work.

Costs: syntax errors are reported on rewritten text and need a column map; `ast.parse`
rejects incomplete input, which is fine because completion needs only the lexer.
Not prototyped: the placeholders, the `=>` rewrite, error mapping.
