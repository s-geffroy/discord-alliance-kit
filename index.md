---
layout: home
title: Préparez le Discord de votre alliance OGame
---

**discord-alliance-kit** part d'un seul fichier de configuration. Vous y décrivez les rôles, les
salons, les accès et les messages épinglés de votre alliance. Le kit vérifie le fichier et vous montre
le serveur obtenu, avant de créer quoi que ce soit.

Il est gratuit, libre (licence MIT) et pensé pour les créateurs d'alliance, même sans expérience du
développement.

## Où en est le projet

Le kit est en développement. **Il ne crée encore rien sur Discord.**

| Fonction | État |
|---|---|
| Vérifier votre fichier de configuration | disponible |
| Afficher le plan du serveur, hors ligne | disponible |
| Créer les rôles et les salons sur Discord | prévu |
| Bot : admissions, invitations, alertes | prévu |
| Fiches des joueurs, inactifs, classement quotidien | prévu |
| Opérations groupées et calculateur de ghosting | prévu |

## Essayer

Il vous faut [Python 3.12 ou plus](https://www.python.org/downloads/) et
[Git](https://git-scm.com/downloads). Ni bot, ni token, ni serveur Discord ne sont nécessaires.

1. Installez le kit dans un terminal :

   ```bash
   pip install git+https://github.com/s-geffroy/discord-alliance-kit
   ```

2. Copiez
   [l'exemple fictif](https://github.com/s-geffroy/discord-alliance-kit/blob/main/exemples/alliance-exemple.yaml)
   dans un fichier `mon-alliance.yaml`, puis adaptez-le.

3. Affichez le plan :

   ```bash
   discord-alliance-kit --config mon-alliance.yaml --plan
   ```

Si le fichier contient des erreurs, le kit les liste toutes, en français.

## Vos comptes et vos secrets

- Le kit ne se connecte jamais au jeu et n'y automatise rien. Les données viendront de l'API publique
  d'OGame, en lecture seule.
- N'écrivez jamais le token de votre bot ni l'adresse d'un webhook dans le fichier de configuration.
- Si un secret a fuité, révoquez-le tout de suite dans Discord. Effacer le message ne suffit pas.

## Aide et code source

Posez vos questions et signalez les bogues dans les
[tickets GitHub](https://github.com/s-geffroy/discord-alliance-kit/issues). Un serveur Discord de
support est prévu. Le code et la spécification sont
[sur GitHub](https://github.com/s-geffroy/discord-alliance-kit).

*Projet indépendant, sans lien avec Gameforge ni Discord.*
