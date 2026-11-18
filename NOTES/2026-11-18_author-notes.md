# Notes from the author after M10 (2026-11-18)

Written by the author at the top of `NOTES/STATUS.md`; moved here verbatim by the
direction session that planned M11. How each is taken: `NOTES/STATUS.md`, "Your notes
of 2026-11-18".

1. Bien qu'on autorise les blocs Python imbriqués sur une ligne, si du P comporte un retour à la ligne, alors il devrait être indenté selon les normes Python

```
if True: if False: ... else: ...  # else goes with innermost if

@ if ...: ...
else: ...         # syntax error

@ if ...: ...
  else: ...       # ok unless it adds lots of complexity to the impl
```

2. Lorsqu'on fait entrer et que le curseur n'est pas à la fin de la commande, mais que la commande est potentiellement complète, qu'il n'y a pas une parenthèse ouverte ou quelque chose comme ça, entrer devrait soumettre la commande.

3. les couleurs sont pas mal sur mes thèmes. (dans intellij, intellij light et one dark vivid, dans Konsole, `/home/jg/perso/soft/dotfiles/home/tag-desktop/local/share/konsole/StoneV1.colorscheme`)

4. quand je tape le début d'une commande passée, je vois en grisé le reste de la commande comme dans xonsh, nice perk mais je ne sais pas comment l'accepter, c'est ni Tab ni flèche haut (pas la cmd préc) ni alt+flèche droite.

5. j'ai pas essayé scénario 11.
