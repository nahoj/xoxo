# xoxo in JetBrains IDEs (PyCharm, etc.)

## 1. File Type

Create file `~/.config/JetBrains/*/filetypes/xoxo.xml` then restart your IDE:

```xml
<filetype binary="false" default_extension="xo" description="xoxo" name="xoxo">
  <highlighting>
    <options>
      <option name="LINE_COMMENT" value="# " />
      <option name="COMMENT_START" value="&quot;&quot;&quot;" />
      <option name="COMMENT_END" value="&quot;&quot;&quot;" />
      <option name="HEX_PREFIX" value="0x" />
      <option name="NUM_POSTFIXES" value="" />
      <option name="HAS_BRACES" value="true" />
      <option name="HAS_BRACKETS" value="true" />
      <option name="HAS_PARENS" value="true" />
      <option name="HAS_STRING_ESCAPES" value="true" />
    </options>
    <keywords ignore_case="false" />
  </highlighting>
  <extensionMap>
    <mapping ext="xo" />
    <hashBang value="xoxo" type="xoxo" />
  </extensionMap>
</filetype>
```

## 2. LSP server

This requires either JetBrains's built-in LSP integration or the LSP4IJ plugin.

Add a server with stdio transport and command `xoxo-lsp` (the full path if the IDE does not see your `$PATH`) and associate it to the xoxo file type.
