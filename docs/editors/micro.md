## xoxo in the micro editor

### 1. Add the file type

Create `~/.config/micro/syntax/xoxo.yaml`, which reuses micro's Python highlighting:

```yaml
filetype: xoxo

detect:
  filename: "\\.xo$"
  header: "^#!.*xoxo"

rules:
  - include: "python"
```

### 2. Add the LSP server

Requires the LSP plugin (`micro -plugin install lsp`).

Add this to your `~/.config/micro/settings.json` (keep any other `filetype=command` pairs in `lsp.server`, separated by commas):

```json
{
    "lsp.server": "xoxo=xoxo-lsp"
}
```

Initialization options go after a second `=`: `xoxo=xoxo-lsp={"jedi": false}`. The plugin does not ask for semantic tokens, so colours come from the syntax file. Completion is on Ctrl-Space (`lsp.tabcompletion` puts it on Tab).
