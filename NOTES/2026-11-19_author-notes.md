# Notes from the author (2026-11-19)

Written by the author at the top of `NOTES/STATUS.md` (commit `a23c5fc`); moved here
verbatim by the T12.1 design session. How each is taken: `NOTES/STATUS.md`, "Your notes
of 2026-11-19".


choix : sur une ligne, `defg:` se rattache au innermost `abc:` qui prend un `defg:`. eg ` if ...: for ...: ... else: ...` → else is 'for'. Same for try: and any other constructs.

à prioriser :
- hooks atuin
- différences avec xonsh : j'aimerais pouvoir trier par domaine comme maintenant mais aussi par catégorie de raison : xoxo intent, robustness, bash/posix compat, ... → soit un fichier genre toml qui est lu par une page html/js, soit du mk mais avec des classes et un js pour présenter différemment
- the amount of text in the project is overwhelming. i can't read it, esp compounding statuses and 100 decisions to confirm. i'd like each thing to be mostly written in 1-2 places. i'd like
  - a docs dir similar to xonsh (`../xonsh/docs/`) except should be smaller.
  - the docs show what matters. For details they can refer
    - to the spec
    - maybe to the code if readable
  - each aspect can be tagged "author", "agent decision", "author via agent" or some other system so that i can approve or amend it
  - it should be very easy to browse and read.
  - for decisions that are too minor to be in the docs, i probably don't need to confirm them. They can be forgotten or listed somewhere not prominent.
  - the doc for differences from xonsh has to duplicate some info ofc but if you can reduce redundancy, go for it
  - likewise the README has to duplicate info. it's not bad in its current form, but some details like config.style can be moved out.
  - list of key bindings?
  - some explanations can be removed. For instance, "Tab on an empty command name asks "Display all N possibilities?" first." doesn't need to be written anywhere. The code contains it; the user will benefit from it; I don't think it needs any amount of explanation. See if other things can just be dropped
  - STATUS should be *much* simpler and cleaned up over time.

