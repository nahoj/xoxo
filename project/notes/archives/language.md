
## Articulation Unix/Python

### Reference: Precedence

https://docs.python.org/3/reference/expressions.html#operator-precedence
[DOCS.md#Precedence](../../../../coconut/DOCS.md#Precedence)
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
