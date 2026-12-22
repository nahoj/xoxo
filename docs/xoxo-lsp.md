# xoxo-lsp

`xoxo-lsp` is a language server for xoxo files. It gives an editor xoxo's own colors (semantic tokens), the compile errors `xoxo FILE` would print (diagnostics) and the prompt's completion. It reads the file with the same scanner, compiler and completion engine as the shell, so the editor and the shell agree. It never runs your code and never reads your rc file.

## Install

`xoxo-lsp` is installed with xoxo itself ([installation](../README.md#xoxo-itself)), check with:

```shell
xoxo-lsp --version
```

See [the JetBrains plugin](https://plugins.jetbrains.com/plugin/31595-xonsh-xoxo-coconut) and [./editors/](index.md#in-your-editor) for instructions to configure xoxo as a language and `xoxo-lsp` in other editors.

The server speaks stdio only; clients usually add `--stdio`, which is accepted.

## What it does

- Colors: the highlighting classes of the prompt, as standard LSP semantic token types. Commands are `function` (builtins also carry `defaultLibrary`), keywords and the `$ `/`@ ` markers are `keyword`, `$(`, `@(` and `![` are `macro`, strings are `string`, escapes in a word are `regexp`, numbers are `number`, `$VARS` and `NAME=` are `property`, operators, redirections and pipes are `operator`, comments are `comment`. Arguments and Python names stay plain, except a name that the file does not bind, which is read from the environment: it is a `property`, as `$NAME`. The editor can ask for the whole file or for a range.
- Diagnostics: the scanner's errors at once, and the compiler's first error shortly after you stop typing, with its `hint:` line. Python's own warnings (`"\d"`, `x is 1`) show as warnings, and so does a name that the file does not bind and that has a lowercase letter: "`foo` is not defined here: it would be read from the environment" (an uppercase name is meant to come from there). It can be wrong, for a file that is `source`d for instance; a file with `source`, `exec`, `globals()` or `from … import *` gets none, as any name may be bound there. Clients that pull diagnostics (IntelliJ, VS Code) pull them; the others are pushed them.
- Completion: commands, paths, variables, Python names and attributes, and carapace and jedi as at the prompt. Typing `-` opens it, so `ls -` lists the short and long options and `ls --` the long ones.
- Hover: the type and documentation of a Python name, in `@(…)` too. A function or class shows its signature, a module its name, anything else `name: type`. Nothing over a command or another form.
- Go to definition: of a Python name, in `@(…)` too, in the file or in another (`os.path.join` goes to `posixpath.py`). A builtin goes to its stub.
- References: the uses of a Python name in this file only, with or without its declaration as the client asks.
- Rename: a Python name the file defines, in this file only; not a name from an import or another file.
- Symbols: the outline of the file: functions, classes with their methods, and the names assigned at the top of the file or of a class. Not imports, nor a function's locals. While the file does not parse, the outline of the last text that did.
- Signature help: while you type the arguments of a call of a Python function, in `@(…)` too: its signature with the parameter you are on, and its docstring. It works while the rest of the file does not parse.
- Not yet: formatting.

For this file:

```xoxo
for f in os.listdir("."):
    $ ls -la @(f) | grep py   # `ls` and `grep` commands, `@(` a macro, `|` an operator
echo (a                       # a diagnostic at once: `(` inside a word, with the hint
```

typing `ls -` completes to the options of `ls` (carapace), and `os.pa` to `os.path`.

## What it does not know

- The rc file and the aliases it defines: completion knows the aliases of a shell without an rc file.
- Your shell's environment: the server has the editor's, so `$PATH` is the editor's.
- Names a file gets from elsewhere: only the names the file itself defines are Python names for it.
- The result of a value pipe: `files = g"*.md" |> sorted` gives `files` no type, so hover shows nothing for it.
- The current directory: it is the workspace folder that holds the file, else the file's directory.

## Initialization options

Two options, set in the client's initialization options (a JSON object); other keys are ignored.

- `carapace` (`true`): complete arguments of commands with carapace, if installed.
- `jedi` (`true`): Python completion after calls, subscripts and literals, hover, go to definition, references, rename and signature help.
