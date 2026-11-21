
project structure: consistent with xonsh ecosystem = similar structure to a `../../../xontrib-template` of the "uv-managed project with `hatchling` backend and PEP 735 dependency groups" variety. if uv not enough to drive everything, add mise for the rest.

prompt text: user expected to use starship or similar, so nothing beyond what ptk does by default.

complétion plus rapide : comment ?

IDE support is not high prio, but if an architecture choice (eg tree-sitter) makes it easy, that counts. to be confirmed.

A priori, pour la première implémentation, on utilise le Runtime de xonsh.  Mais je préfèrerais que le langage soit compatible avec une implémentation qui serait plus modulaire et qui serait en plus grande partie du Python standard. Xonsh construit des objets pipeline entiers avant de les exécuter d'un bloc. Je pense qu'au lieu de ça, on devrait pouvoir à l'avenir convertir chaque partie unix d'une commande dans un objet/processus python, puis que les | |> etc soient des compositions python standard. C'est juste une idée.
