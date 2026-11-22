# Editors

`xoxo-lsp` is a language server for xoxo files. It gives an editor xoxo's own colours (semantic tokens), the compile errors `xoxo FILE` would print (diagnostics) and the prompt's completion. It reads the file with the same scanner, compiler and completion engine as the shell, so the editor and the shell agree. It never runs your code and never reads your rc file. What was and was not tried is stated per editor below.

## Install [agent]

    uv tool install xoxo
    xoxo-lsp --version

`xoxo-lsp` is installed with xoxo itself. The server speaks stdio only; clients usually add `--stdio`, which is accepted.

## What it does [agent]

- Colours: the highlighting classes of the prompt, as standard LSP semantic token types. Commands are `function` (builtins also carry `defaultLibrary`), keywords and the `$ `/`@ ` markers are `keyword`, `$(`, `@(` and `![` are `macro`, strings are `string`, escapes in a word are `regexp`, numbers are `number`, `$VARS` and `NAME=` are `property`, operators, redirections and pipes are `operator`, comments are `comment`. Arguments and Python names stay plain.
- Diagnostics: the scanner's errors at once, and the compiler's first error shortly after you stop typing, with its `hint:` line.
- Completion: commands, paths, variables, Python names and attributes, and carapace and jedi as at the prompt. Typing `-` opens it, so `ls -` lists the short and long options and `ls --` the long ones.
- Not yet: hover, go to definition, references, symbols, signature help, formatting.

## What it does not know [agent]

- The rc file and the aliases it defines: completion knows the aliases of a shell without an rc file.
- Your shell's environment: the server has the editor's, so `$PATH` is the editor's.
- Names a file gets from elsewhere: only the names the file itself defines are Python names for it.
- The current directory: it is the workspace folder that holds the file, else the file's directory.

## Initialization options [agent]

Two options, set in the client's initialization options (a JSON object); other keys are ignored.

- `carapace` (`true`): complete arguments of commands with carapace, if installed.
- `jedi` (`true`): Python completion after calls, subscripts and literals.

## JetBrains IDEs [agent]

Through the LSP4IJ plugin's user-defined language server, with no xoxo plugin. Not tried by the agent: the settings below follow LSP4IJ's documentation (`docs/UserDefinedLanguageServer.md`) and are the author's to check by hand.

- Install LSP4IJ from the Marketplace, then Settings, Languages & Frameworks, Language Servers, `+`, New Language Server.
- Name `xoxo`, command `xoxo-lsp` (the full path from `which xoxo-lsp` if the IDE does not see your `$PATH`).
- Mappings, File name patterns: pattern `*.xo`, language id `xoxo`. A script without an extension is mapped by its name.
- Colours: Settings, Editor, Color Scheme, Language Server. The semantic token types above each have a row there.

## VS Code [agent]

VS Code starts a language server only from an extension, and xoxo has none (decision 123). Use a generic extension that starts a server by command, if you have one, with `xoxo-lsp` and the file pattern `*.xo`. Not tried.

## Neovim [agent]

For Neovim 0.11 or newer. Not run (`nvim` was not installed when this page was written).

    vim.filetype.add({
      extension = { xo = "xoxo" },
      pattern = {
        [".*"] = function(path, bufnr)
          local first = vim.api.nvim_buf_get_lines(bufnr, 0, 1, false)[1] or ""
          if first:match("^#!.*xoxo") then return "xoxo" end
        end,
      },
    })

    vim.lsp.config("xoxo-lsp", {
      cmd = { "xoxo-lsp" },
      filetypes = { "xoxo" },
      root_markers = { ".git" },
    })
    vim.lsp.enable("xoxo-lsp")

Semantic token colours come from the highlight groups `@lsp.type.function.xoxo` and the like.

## Helix [agent]

Not run (`hx` was not installed when this page was written). In `languages.toml`:

    [language-server.xoxo-lsp]
    command = "xoxo-lsp"

    [[language]]
    name = "xoxo"
    scope = "source.xoxo"
    file-types = ["xo"]
    shebangs = ["xoxo"]
    language-servers = ["xoxo-lsp"]

Helix does not ask for semantic tokens as far as its issue tracker (helix-editor/helix#10343) and documentation say, and the page did not check a release. If so, Helix shows no colours for xoxo files, and gives the diagnostics and the completion only.
