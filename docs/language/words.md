# Words

In Unix-shell code, a basic command is a ***list*** (`L`) of words. A **word** is a run of adjacent parts with no whitespace between them.

## Parts

- bare text: literal
- `\c`: before an ASCII character but a letter or a digit, that character, literal (`foo\ bar`, `\*`, `\$`, `\.`); before a letter, a digit or a non-ASCII character, the backslash is kept (`rg \bfoo\b`, `grep -E \d+`), where bash and zsh drop it. Backslash-newline joins lines.
- `$NAME`, `${NAME}`: the value of the variable `NAME`, [looked up as the name is in Python](reference.md#variables), as text, one argument. An error if unset.
- `${NAME:-default}`: the value, or `default` when unset or empty
- `$?`: the exit status of the last command, as a string
- `$(L)`, `${ L }`: the value of the list `L`, converted to arguments. Captured text is one argument.
- `<(L)`: the path of a temp file that holds what the list `L` writes to stdout (bash's process substitution, as a file rather than a stream). `L` runs to the end first, as in `$(L)` (in a subshell; a failure raises before the command runs), and the file is removed when the command that names it ends (a background job: when it is waited for). Part of a word as `$(L)` is: `--file=<(ls)`; not inside `"…"`. `cat < <(L)` redirects from it. In P, `<(` is a comparison
- `@(X)`: the value of the Python expression `X`, converted to arguments
- `@name`, `@name(args)`: `@(name)` and `@(name(args))`; see below
- `*` `?` `[…]` `**`: glob; `(N.)` at the end of a word: glob qualifiers (Expansion, step 5)
- `~`, `~user`: the home directory, at the start of a word and after an unquoted `=` (`NAME=~/x`, `--prefix=~/x`, as in Xonsh). A `~name` that starts a word and names no user is an error (quote or escape the `~` to keep it); after an `=` it stays text, and so do bash's `~-`, `~+` and `~N`
- `{a,b}`, `{1..5}`, `{a..e}`: brace expansion; `{}` and `{x}` are literal
- strings: see Strings

`$` followed by anything else (whitespace, end of word) is an error: write `\$` or quote it. `$((` is an error too, in a word and in `"…"`: arithmetic is written `@(n + 1)`, and `$(L)` already runs in a subshell, so a subshell right inside it is written with a blank, `$( (…) )`.

`@` is special only in `@(` and in `@name`. Elsewhere it is literal: `user@host`, `HEAD@{1}`, `--o=@x`, `@~2` need no quoting.

**`@name` and `@name(args)`** are `@(name)` and `@(name(args))`: the same value, the same expansion (a list gives several words, joined to the rest of the word), `args` being Python text as in `@(…)`. They start a word or follow a closing quote, and the word then ends or a quote opens: `@d"/out.txt"`, `"pre"@d`, `"$p"@latest`. A name is a letter or `_` and what Python allows after. Literal, as before: `@` alone or followed by another character (`@{u}`, `@8.8.8.8`, `@.env`), `@` after other text, `@` inside `"…"`, and the first word of a statement (a decorator). An error, nothing runs, when what follows is not a quote or the end of the word:

- bare text (`@types/node`, `@data.json`): write `@(types)/node`, or quote it, `'@types/node'`
- an attribute, a subscript or a second call (`@x.y`, `@x[0]`, `@f(a)(b)`, `@f(a).b`): not supported yet; write `@(…)`
- a string prefix, `f r b u p g`, before a quote (`@f"…"`): write `@(f)"…"` for the value or `@(f"…")` for a Python string

A `NameError` from such a word says that `'@name'` is the literal word.

```xoxo
echo @user@host           # error: bare text after the name
git add @files           # the list `files`, one argument per element
curl -d @f(1)"x"          # the value of `f(1)`, then `x`
```

`(` inside a word is an error, except in `$(`, `@(`, in a glob class (below), in glob qualifiers (Expansion, step 5), and in the first word of a statement, which it makes P.

**Brackets match.** In U text, every `(`, `)`, `[`, `]`, `{`, `}` that is not quoted, escaped, in a comment, in the default of `${NAME:-default}` or inside a glob class must be matched by one of its kind, properly nested (`[{]}` is an error), within its command: one still open at a `;`, `|`, `&&`, `||` or at the closer of the form around it is an error, and so is a closer that matches nothing (`echo }`, `echo a]`, `tr { [`: write `\}`, `'['`). A newline inside an open bracket continues the line, as a blank (`[ -f x` then `]` on the next line). Each form has its own brackets: `$(…)`, `@(…)` and `"…"` hide theirs from the word around them. Once matched, a bracket plays the role its context gives it: `(` opens a subshell or a form; `[` is a glob class, the command `[` and its last argument `]`, or opens `![`; `{` is a brace expansion, a literal pair (`{}`, `{x}`, `HEAD@{1}`, `{{ .Title }}`), a group `{ L }` or `${ L }`. A command name follows the same rule and needs nothing else: `{}` is a command name like any word.

A **glob class** is a `[` and the `]` that ends it in the same piece of bare text, as bash and the wcmatch library read it:

- `!` or `^` right after `[` negates it (`[^a]` is `[!a]`)
- a `]` right after `[`, `[!` or `[^` is a member (`[]a]`, `[!]a]`)
- `[:alpha:]` and the other POSIX classes (`alnum`, `alpha`, `ascii`, `blank`, `cntrl`, `digit`, `graph`, `lower`, `print`, `punct`, `space`, `upper`, `word`, `xdigit`) are members (`[[:alpha:]]`, `[[:alpha:][:digit:]_]`)
- a `/` is not a member, so `[a/b]` is no class
- its content is no bracket, so it may hold `(`, `)`, `{`, `}`, `[` (`*.[(]`, `*[[]*`); it holds no blank, quote, escape, `$`, `@(` or operator
- a class whose first member is `]` is an error where a `]` could also end something (directly in `![…]` or `$[…]`, or inside an open `[`): write the command in a group, `![{ ls []a] }]`

A word starting with `@$(` (Xonsh's splitting capture) is an error whose hint gives the xoxo form (`@($(…).split())`). `@$(` inside a word (`user@$(hostname)`) stays a literal `@` followed by a substitution. A word starting with `![`, `$[` or `!(` is an error except as the first word of a statement, which is then P: their values are not arguments.

A glob in command position is an error. `#` at the start of a word begins a comment.

`$NAME` is never split. A variable holding a command with arguments (`EDITOR="code -w"`) is used as `@(shlex.split($EDITOR)) file`.

```xoxo
echo foo\ bar \* \$HOME      # prints foo bar * $HOME
echo ${HOME}x ${NOPE:-d}  # the value then x; d
echo ~/src --prefix=~/x   # the home directory twice
echo {a,b}{1,2} f{,.bak}  # prints a1 a2 b1 b2 f f.bak
echo $((1 + 2))           # error, hint: write arithmetic as `@(…)`
```

## Strings

- `'…'`: literal: no escapes, no substitution
- `"…"`: similar to bash and zsh: `$NAME`, `${NAME}`, `${NAME:-d}`, `$?` and `$(…)` are substituted; `\\`, `\"`, `\$` and backslash-newline are escapes, and any other backslash is kept. Except:
  - `${ … }` and `@(…)` are substituted too, and `\@` is an escape;
  - backquotes are literal, so `` \` `` is two characters;
  - `$((…))` is an error (write arithmetic as `@(…)`).
- `'''…'''` is `'…'` and `"""…"""` is `"…"`, and they may contain newlines and their quote character.

One-quote strings may also span lines. Single quotes stay literal as in bash because programs passed as arguments (`jq`, `awk`, `sed`, regexes) rely on it. Double quotes follow bash for the same reason: `"\bfoo"`, `"\d+"`, `"a\|b"` reach the program unchanged.

Inside `$(…)` and `@(…)` within double quotes, scanning starts afresh, so quotes nest: `"$(git log -1 --format="%h")"`.

```xoxo
echo 'a $HOME' "a $HOME" "a\d" "a\$HOME"    # prints a $HOME, a /home/me, a\d, a$HOME
grep -E "\d+|\bfoo" f                       # the program gets \d+|\bfoo as typed
cat <<< """two
lines"""
```

For C escapes or Python string semantics (f-strings), use `@("…\n")` or `@(f"…")`. A string prefix glued to a quote at the start of a word (`echo f"x"`, `echo p"x"`) is an error: the hint gives both readings: ``use `@(f"…")` for a Python string`` (``use `@(p"…")` for a path`` for a p prefix, ``start the line with `@ ` for a path`` when the p-string starts the line: `@ p"~/a" / "b" |> print`), or the text, by quoting the letters (`'f'"x"`).

A `g` prefix glued to a quote at the start of a word (`echo g"x"`, `echo gp'x'`, `echo pg"x"`, `echo fg"x"`) is an error too, with the hint "a word is a glob already: write it without `g` and the quotes" (``start the line with `@ ` for a glob`` when it starts the line). Before, `echo g"x"` printed `gx`, as bash does.

## Expansion

For each word, when its command is reached, in this order:

1. brace expansion (on the source text);
2. `=NAME`: a word that is `=` and a name (`=python3 -V`, `ls -l =git`, as zsh's) is the path of the first executable file of that name in `$PATH` (aliases and builtins are skipped). No such program is an error; so is `=NAME` followed by more of a word (`=ls*`, `=ls"x"`), but `=`, `==`, `=-x`, `=1`, `=/bin/ls` and a quoted `'=ls'` stay text, so `[ a == b ]` works. Not done in `[[ … ]]`. `=(cmd)` is an error whose hint is `<(cmd)`;
3. tilde expansion;
4. `$NAME`, `$?`, `$(…)`, `@(…)` substitution. A list value produces one word per element, combined with the rest of the word like a brace expansion (`@(names).txt`);
5. globbing. Only glob characters written unquoted in the source are active; substituted values are matched literally. `*`, `?` and classes as in bash; `**` matches any number of directories without descending into symbolic links to directories (bash ≥ 4.3); `***` descends into them (zsh's). Names starting with `.` are matched only by patterns starting with `.`, unless `config.dotglob` (bash's `dotglob`; `.` and `..` never). Matching is case-sensitive unless `config.nocaseglob` (bash's). A pattern with no match is an error, as with bash's `failglob`, except in a word with braces (below); `config.failglob = False` passes it unchanged, as bash does by default. Glob qualifiers, `(N)` and the like, change this word by word (below).

Results are never split or expanded again.

**Glob qualifiers** (zsh's). A `(…)` glued to the end of a word, a g-string's content included, holds qualifiers: `ls *(.)`, `rm -r build*(/N)`, `echo **/*.log(.n)`. The word is a glob even with no glob character: `f(N)` is `f` if it exists and nothing otherwise. Substituted values stay literal, as in any glob. With braces, every alternative gets the qualifiers (`*.{py,md}(N)`). The qualifiers, in any order and number:

- `N`
  - no match gives nothing, whatever `failglob` says
- `D`
  - `dotglob` for this pattern
- `.` `/` `@` `*` `F`
  - the paths that are regular files, directories, symbolic links, executable regular files, non-empty directories; the tests combine with *and* (`*(.*)`: executable files)
  - the tests look at the file itself, so a link is only `@`
- `^`
  - negates each test after it; a second `^` undoes it (`*(^/)`, `*(^@/)`: neither a link nor a directory)
- `-`
  - the tests after it look at what a link points to, and a second `-` undoes it (`*(-/)`: directories and links to directories); a broken link fails `.`, `/`, `F` and `*` and passes `@`, so `*(-@)` lists the broken links
  - it does not change where `**` and `***` descend
- `n`
  - numeric order, `f2` before `f10`: `natsort` with its default algorithm on the list in code-point order, so ties (`a01`, `a1`) keep it; not zsh's: `a1b` comes before `a01c`

The matches are sorted by code point unless `n`. Any other qualifier is an error that names it; a `|` inside (zsh's `*.(py|md)`) is "not implemented yet". The `(` must follow a part of the word and be followed by its end (a blank, `;`, `|`, `&`, `<`, `>`, a `)` that closes a form, or the closing quote of a g-string): otherwise it is the error `(` inside a word. Qualifiers are an error in command position (as a glob), in the value of `NAME=value` and in the string of `<<<`, which are not globbed.

Brace expansion follows bash, as the `bracex` library implements it. An unquoted `{` and its matching unquoted `}` with at least one unquoted comma between them, at their own nesting level, give one word per alternative, left to right; alternatives may be empty and may nest: `f{,.bak}` gives `f f.bak`, `{a,b}{1,2}` gives `a1 a2 b1 b2`, `{a,b{c,d}}` gives `a bc bd`. Quotes, escapes, `$(…)`, `@(…)` and `${…}` hide the `{`, `,` and `}` inside them, and an alternative may hold them: `{a,"b c",$X}`. `{X..Y}` and `{X..Y..S}` are sequences of integers (`{5..1}`, `{1..10..2}`; a leading zero pads every number to the widest, `{01..10}`) or of single letters of the same case (`{a..e}`). An unmatched brace is an error: `\{a,b` gives `{a,b`. Any other pair of braces is literal (`{}`, `{x}`, `HEAD@{1}`) and the braces inside it still expand: `{x{a,b}}` gives `{xa} {xb}`. Where `bracex` differs from bash, xoxo follows `bracex` (a step of 0 counts as 1). A word whose braces would give more than 1000 words is an error.

Each word that brace expansion gives then goes through steps 2–5 on its own: `~` starts a word again (`{~,/tmp}/x`), and only the words that hold a glob are globbed. In a word without braces each glob needs a match, an `@(list)` alternative included. In a word with a brace expansion a glob with no match is dropped (`*.{py,md}` with `a.py` and no `.md` file gives `a.py`), and the word is an error only when none of its globs matches (`*.{zz,yy}`: "no match for '*.zz', '*.yy'"; a quoted or glob-free alternative does not count). With `config.failglob = False`, a glob with no match is passed as typed, as in bash and Xonsh (`*.{py,md}` gives `a.py *.md`, in the order of the alternatives). A brace expansion is an error in command position (as a glob) and as a redirection target (a target is one word); in the value of `NAME=value` before a command it is literal, as in bash.

```xoxo
echo {5..1} {01..03} {1..10..4} {a..e}     # 5 4 3 2 1, 01 02 03, 1 5 9, a b c d e
echo {x{a,b}} \{a,b                        # {xa} {xb}, then {a,b}
echo @(names).txt                          # names = ["a", "b"]: a.txt b.txt
echo *.{py,zz}                             # only the .py files: the `*.zz` is dropped
ls *.{zz,yy}                               # error: no match for '*.zz', '*.yy'
```
