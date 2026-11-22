# xoxo in Kate

Add this to your `~/.config/katemoderc`:

```ini
[xoxo]
Highlighting=Python
Highlighting Generated=false
Highlighting Version=
Indenter=python
Mimetypes=
Priority=0
Section=Scripts
Variables=kate: indent-pasted-text false;
Wildcards=*.xo;
```

Then create or merge this into your `~/.config/kate/lspclient/settings.json` (requires the bundled "LSP Client" plugin to be enabled):

```json
{
    "servers": {
        "xoxo": {
            "command": ["xoxo-lsp"]
        }
    }
}
```
