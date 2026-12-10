# Ongoing stuff  (<= 15 lines; rewritten, not appended; older content is in git; what goes here: AGENTS.md)

- T37 built and ticked, not reviewed. Decision 199.
- Choices (agent, T37):
  - a glued `(…)` that is no qualifier list (`echo f(x)`) is now "`x` is not a glob qualifier", with the old hint added; a `(` with a blank, quote or `$` inside, or not at the word's end, keeps "`(` inside a word"
  - `^` and `-` toggle for the letters after them, as in zsh; `*(^@/)` is neither a link nor a directory
  - a word with qualifiers and no match, without `N`, `failglob` off: passed as typed, parentheses included
  - `NAME=value` and `<<<` refuse qualifiers (parser error); `[[ … ]]` is untouched (its `(` is an operator)
  - highlighting reuses `u.escape` for the qualifiers (no new class)
- Backlog (agent-proposed.md): `*.(py|md)`, `o`/`O`, `[a,b]`, `e:…:`, `+func`; completion after `(…)`.
