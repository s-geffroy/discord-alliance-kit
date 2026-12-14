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

La version 0.2 est une **version candidate**. Essayez-la d'abord sur un serveur Discord de test.

| Fonction | État |
|---|---|
| Vérifier votre fichier et afficher le plan, hors ligne | disponible |
| Créer les rôles, les salons et les accès sur Discord | à l'essai |
| Bot : candidats, invitations, spécialités, alertes, journal | à l'essai |
| Fiches des joueurs, inactifs, classement quotidien | prévu |
| Opérations groupées et calculateur de ghosting | prévu |

## Commencer

1. [Installez le kit et affichez un premier plan]({{ '/installation/' | relative_url }}), sans bot ni
   token.
2. [Adaptez la configuration]({{ '/configuration/' | relative_url }}) à votre alliance.
3. [Lisez la page Sécurité]({{ '/securite/' | relative_url }}) avant d'inviter le bot.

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
