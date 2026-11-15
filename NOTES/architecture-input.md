
project structure: consistent with xonsh ecosystem = similar structure to a `../../xontrib-template` of the "uv-managed project with `hatchling` backend and PEP 735 dependency groups" variety.

coconut non maintenu : en intégrer ou librairiser une partie plutôt que de le prendre tel quel ?

prompt: user expected to use starship or similar, so nothing sophisticated

complétion plus rapide : comment ?

IDE support is not high prio, but if an architecture choice (eg tree-sitter) makes it easy, that counts. to be confirmed.

A priori, pour la première implémentation, on utilise le Runtime de xonsh.  Mais je préfèrerais que le langage soit compatible avec une implémentation qui serait plus modulaire et qui serait en plus grande partie du Python standard. Xonsh construit des objets pipeline entiers avant de les exécuter d'un bloc. Je pense qu'au lieu de ça, on devrait pouvoir à l'avenir convertir chaque partie unix d'une commande dans un objet/processus python, puis que les | |> etc soient des compositions python standard.
