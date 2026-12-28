# The README's demo. Render from the repository root, after `uv sync`: vhs tools/demo.tape
Output docs/assets/demo.gif

Set Shell bash
Set FontSize 20
Set Width 1400
Set Height 560
Set Padding 20
Set Theme "Catppuccin Mocha"
Set TypingSpeed 55ms

Hide
Type "source tools/demo_setup.sh" Enter
Sleep 6s
Ctrl+L
Sleep 500ms
Show

# 1. Python does the renaming, Unix commands do the rest
Type "ls photos"
Enter
Sleep 1.2s
Type `for p in gp"photos/*.jpeg": $ mv @p @(p.wi`
Tab
Sleep 1.2s
Type "suf"
Tab
Sleep 600ms
Type `(".jpg"))`
Sleep 600ms
Enter
Sleep 800ms
Type "ls photos"
Enter
Sleep 1.5s

# 2. A command's output in a Python loop, a command in its body
Type `for b in $(git branch --format='%(refname:short)' --merged).splitlines(): if b != "main": $ git branch -d @b`
Sleep 1.2s
Enter
Sleep 2s

# 3. From a command to Python values, shown as a table
Type "import json"
Enter
Sleep 500ms
Type `jq -s . logs/access.jsonl |> json.loads |> rows => [r for r in rows if r["ms"] > 500]`
Sleep 1s
Enter
Sleep 4s
