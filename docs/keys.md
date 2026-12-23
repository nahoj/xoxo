# Keys

Every key xoxo binds or changes. The prompt is prompt_toolkit's, so its emacs keys work as usual (see its [key bindings](https://python-prompt-toolkit.readthedocs.io/en/stable/pages/advanced_topics/key_bindings.html)): ^A ^E ^K ^U ^W, Alt+B and Alt+F, ^Y, ^_ for undo.

| Key | What it does |
|---|---|
| Enter | In an open menu of several candidates, accepts the selected one.<br>With `config.autopair`: before closers only, after a blank (not in a one-line string), goes to a new line; in an empty pair of brackets, opens it on three lines.<br>Else runs the input when it is whole (anywhere on its last line), or starts the next line, indented<br>([how](interactive.md#enter-and-several-lines)). |
| Alt+Enter | Always runs the input, wherever the cursor is, even an unfinished one (its error is shown).<br>As xonsh. |
| Shift+Enter | Always starts a new line. As Xonsh,<br>with the same [terminal support](https://xon.sh/keyboard_shortcuts.html). |
| `(` `[` `{` `'` `"` | Insert the closer too, before a blank, a closer or the line's end; not in a string or a comment.<br>A third quote closes the triple-quoted string too.<br>`config.autopair`. |
| `)` `]` `}` | Steps over the closer of the open bracket, also at the start of the next line from a line of blanks.<br>On a line of blanks, goes back to its opener's line ([how](interactive.md#enter-and-several-lines)). |
| Backspace | In an empty pair, `(` `)`, deletes both; in a pair opened on three lines, folds it back.<br>In a line's indentation, goes back one level ([how](interactive.md#enter-and-several-lines)). |
| Tab | Completes.<br>With several candidates a menu opens and Tab moves through it. |
| Right, ^E, ^F | Take the whole grey suggestion (at the end of the line). |
| Alt+Right, Ctrl+Right | Take one word of the grey suggestion.<br>Without one, Alt+Right moves a word forward. |
| Up, Down | With text typed, walk the history entries that start with it; with none, walk all of them. |
| ^R | Searches the history, as prompt_toolkit does.<br>With atuin's Xonsh script loaded from the rc file (see [interactive.md](interactive.md#atuin)), it is atuin's search instead: its choice replaces the line, and Enter in it runs the choice. |
| Enter in ^R | Ends the search and acts as Enter on the line found: a complete line runs. |
| ^C | Clears the line.<br>In a running command, interrupts it. |
| ^D | Leaves, on an empty line.<br>With stopped jobs it warns once; a second ^D leaves. |

For example:

```xoxo
ls |⏎                     # Enter: the input is not finished, so a new line
wc -l⏎                    # Enter: whole, it runs `ls | wc -l`
if a: x()⇧⏎               # Shift+Enter: a new line, whatever the input
else: y()⌥⏎               # Alt+Enter: runs both lines
git st⇥                   # Tab: completes (a menu when there are several)
```
