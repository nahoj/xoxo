# xoxo in Sublime Text

In your User package (Preferences > Browse Packages…, then `User`), create the following files:

`xoxo.sublime-syntax`:

```yaml
%YAML 1.2
---
name: xoxo
scope: source.xoxo
version: 2
#extends: Packages/Python/Python.sublime-syntax  # optional
file_extensions: [xo]
first_line_match: '^#!.*\bxoxo\b'
contexts:
  main: []
```

`xoxo Comments.tmPreferences`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
	<key>scope</key>
	<string>source.xoxo</string>
	<key>settings</key>
	<dict>
		<key>shellVariables</key>
		<array>
			<dict>
				<key>name</key>
				<string>TM_COMMENT_START</string>
				<key>value</key>
				<string># </string>
			</dict>
		</array>
	</dict>
</dict>
</plist>
```

And create or merge this into `LSP.sublime-settings` (Requires the LSP package: Package Control: Install Package, LSP):

```json
{
    "semantic_highlighting": true,
    "clients": {
        "xoxo": {
            "enabled": true,
            "command": ["xoxo-lsp"],
            "selector": "source.xoxo",
            "initializationOptions": {}
        }
    }
}
```

`semantic_highlighting` is off by default in LSP. Turn it on to get xoxo's colors, which are drawn over the Python syntax's colors.
