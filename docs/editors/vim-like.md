# xoxo in vim-style editors

## Helix [agent]

Untested. In `languages.toml`:

    [language-server.xoxo-lsp]
    command = "xoxo-lsp"

    [[language]]
    name = "xoxo"
    scope = "source.xoxo"
    file-types = ["xo"]
    shebangs = ["xoxo"]
    language-servers = ["xoxo-lsp"]

Helix does not ask for semantic tokens as far as its issue tracker (helix-editor/helix#10343) and documentation say, and the page did not check a release. If so, Helix shows no colors for xoxo files, and gives the diagnostics and the completion only.

## Neovim [agent]

For Neovim 0.11 or newer. Untested.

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

Semantic token colors come from the highlight groups `@lsp.type.function.xoxo` and the like.
