## décisions

';' ne devrait pas impliquer unix à droite, si python a gauche on attend python à droite


ok pour parenthèse dans le 1er mot => python


.returncode et .pipestatus → oui, suppr .rc et .rcs


implémenter $LAST_RETURN_CODE


`#` for comment → do like xonsh, not only at start of word


~, ~user expanded in xonsh → surely not anywhere?


`$FOO=bar cmd` in xonsh → no xonsh doesn't do that, you have to use `env ...`


`source foo` should mean xoxo. can be post-mvp but should be done. we can have compat mode like xonsh does, eg source-bash, source-xonsh


## À discuter

- Je vois pas mal de refs dans les docs au futur runtime indépendant de Xonsh.  De mon point de vue, ce n'est pas sûr du tout que ça existe. C'est juste une possibilité que je ne voulais pas fermer totalement. but no need to defer stuff to "when we have it", unless you tell me that we're fighting the xonsh runtime having our own runtime would make the project significantly healthier.

- i thought of the default prompt symbol to be @$ to distinguish from bash and others. or is single-char better?

- do we need decorators and if so, why do they start P mode when in xonsh they're mostly for U iirc

### Syntaxe $() etc

a priori remplacer ?anything par !anything

!() capture ou non selon heuristique. on peut légitimement rendre le comportement constant → plus de @thread/unthread

xonsh n'a pas de type Result, c'est [Hidden]CommandPipeline ou type simple. does a Result type have real value?
ot1h theres a meaningful dif btw a running thing and final data. otoh several fields are similar, et même une fois l'exécution du CommandPipeline terminée, on veut pouvoir lire les données dans l'objet.

J'ai plutôt envie de pouvoir dire qu'on connaît le type retourné par une forme donnée, eg `$(): str`. mais voir si ça ferme des portes.

/!\ A la cible, il faut que le Python qui lit du Unix capturé puisse recevoir les données streamées. Si ce n'est pas dans le MVP, au moins se laisser la possibilité de le faire proprement plus tard.

### Syntaxe capture

la syntaxe $(... >) pour la capture est à revoir, trop confusant par rapport à xonsh et bash

les redirections collées, j'hésite entre prendre, jeter, ou faire qqch de ressemblant mais moins piégeux venant de bash. on peut faire une erreur en attendant. que font d'autres shells modernes tq ysh ?

idée : one-letter opts right after the opening paren, eg `$(-eO ...)` captures err and not out

