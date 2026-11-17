A shell language mixing common Unix syntax with Python in a way strongly inspired by xonsh and simple coconut.

References:
- `../../xonsh/docs/tutorial.rst` (~57k chars, ~1800 lines)
- `../../xonsh/docs/subprocess.rst` (~8k chars, ~300 lines)
- `../../coconut/DOCS.md` (~228k chars, ~5k lines)

Key inherited aim from Xonsh: to bring the power and cleanliness of Python to the shell without making it less productive than regular shell.

**Key improvement aim over Xonsh:** Une saisie de commande fluide
- coule naturellement de gauche à droite, en limitant le besoin de revenir sur ce qui a déjà été écrit
- syntaxe sans ambiguïté, notamment l'articulation unix/python, tant pour l'exp utilisateur que pour la robustesse/sécurité du code
- complétion *prévisible* et rapide
- éventuellement, au cas par cas: meilleure compatibilité bash/zsh dans les parties unix, eg `VAR=val cmd`

Unverified hypothesis: Xonsh was intended to unify Unix and Python into a single regular syntax and only got halfway there bc they are too different and serve different purposes. Instead, for xoxo, we let both syntaxes exist, bien délimitées.

Moins prioritaire :
- coloration syntaxique (mais pourrait être facile une fois qu'on a la complétion, auquel cas à faire tout de même)
- écriture de scripts #!, support IDE

Non-goals:
- faire de l'algo de haute volée avec des constructions d'ordre supérieur. On prend de Coconut ce qui est gratuit mais on sacrifie sans regret ce qui pose difficulté
- POSIX compatibility or full anything compatibility

Idées clés:
- Enchainement d'expressions unix et python à l'aide d'opérateurs infixes
  - `|` etc (pipelines unix)
  - `|>` et autre syntaxe fonctionnelle de base py/coco
  - autres plus spécifiques à définir pour l'articulation U/P
- Syntaxe régulière dans la mesure du possible
- blocs python multiples sur une ligne (dans les limites de la non-ambiguïté) : `with ...: for ...: print(...)` 
- si possible, \ sans quotes dans les parties unix
