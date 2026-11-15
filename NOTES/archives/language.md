A shell language mixing common Unix syntax with Python in a way strongly inspired by xonsh and simple coconut.

References:
- `../../../xonsh/docs/tutorial.rst` (~57k chars, ~1800 lines)
- `../../../xonsh/docs/subprocess.rst` (~8k chars, ~300 lines)
- `../../../coconut/DOCS.md` (~228k chars, ~5k lines)

Key inherited aim from Xonsh: to bring the power and cleanliness of Python to the shell without making it less productive than regular shell.

**Key improvement aim over Xonsh:** Une saisie de commande fluide
- coule naturellement de gauche à droite, en limitant le besoin de revenir sur ce qui a déjà été écrit
- syntaxe sans ambiguïté, notamment l'articulation unix/python, tant pour l'exp utilisateur que pour la robustesse/sécurité du code
- complétion *prévisible* et rapide
- éventuellement, au cas par cas: meilleure compatibilité bash/zsh dans les parties unix, eg `VAR=val cmd`

Unverified hypothesis: Xonsh was intended to unify Unix and Python into a single regular syntax and only got halfway there bc they are too different and serve different purposes. Instead, for xoxo, we let both syntaxes exist, bien délimitées.

Moins prioritaire :
- coloration syntaxique (mais pourrait être facile un fois qu'on a la complétion, auquel cas à faire tout de même)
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
- blocs python multiples sur une ligne (dans les limites de la non-ambiguïté): `with ...: for ...: print(...)` 
- si possible, \ sans quotes dans les parties unix


## Articulation Unix/Python

### Reference: Precedence

https://docs.python.org/3/reference/expressions.html#operator-precedence
[DOCS.md#Precedence](../../../coconut/DOCS.md#Precedence)
https://zsh.sourceforge.io/Doc/Release/Shell-Grammar.html#Shell-Grammar

Bash/Zsh: `echo foo   | |&   && ||   ; & &| &! \n`
Bash/Zsh test/[[]]: `!   &&   ||`

Python:  `**         * /   + -   << >>   &   ^   |                            == < in is   not   and   or   x if c else y   lambda`
Coconut: `**   f x   * /   + -   << >>   &   ^   |   ..   ..> ..*>   |> <*|   == < in is   not   and   or   x if c else y   =>`

xonsh disambig: `**   * /   + -   << >>   < <= > >=   == !=   &   ^   |`
Xonsh python: same as Python with `&& and` and `|| or`
Xonsh subprocess: `|   &   &&   ||   ;`

### Ideas

xoxo python: somewhere btw bitwise or `|` and `|>`, `$ ` qui signifie prendre ce qu'il y a à droite, l'exécuter comme une commande, retourner une string. `! ` same but returns the subprocess (iirc xonsh) object that can be evaluated as an int or bool for its return status
xoxo unix: below `|`, `@ ` means take what's to the right, evaluate it as a python expr and get the value

Quand on commence à taper au prompt, on est en syntaxe Unix. Si on tape `@ `, donc, on passe en Python. Si on commence la ligne par un mot clé de bloc python (if, for, with, try), on passe aussi en python.  A part ça, en syntaxe UNIX, les mots-clés Python ne sont pas des mots-clés.

Dans du Python, une nouvelle ligne est par défaut du Python. Si elle commence par `$ `, donc, elle devient Unix.


### U/P vs capture ou non vs synchrone ou non

Yes/no parameters:
* synchrone
* "captured" input
* captured stdout
* captured stderr
* env dédié ou partagé avec la commande parente

#### Pour U dans U/P

As its core, running a U command creates a process object that
- is async
- doesn't capture
- doesn't share context

However, language-side, a process object is awaited as soon as it is run and evals to a Result, unless the command ends with `&`. (Insert a sane generalization for pipelines.)

If the command ends with >, 2> or &> (and no file descr after), then stdout and/or err is captured. The 2 can combine with `... 2> &` for instance.

$() is a "predef" that
- awaits
- captures stdout, not stderr
- evals as the stdout

${} same except shared context (post-MVP)

On pourra éventuellement décider d'ajouter d'autres sucres à l'avenir tq les !() $[] ![] xonsh.
