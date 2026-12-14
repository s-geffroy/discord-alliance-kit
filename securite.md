---
layout: page
title: Sécurité
permalink: /securite/
---

## Protéger le token

Le token donne le contrôle complet du bot. L'adresse d'un webhook permet d'écrire dans votre salon.

- Gardez le token dans un fichier que vous seul pouvez lire. Sous Linux et macOS :
  `chmod 600 token.txt`.
- Ne le mettez ni dans la configuration, ni dans un dépôt Git, ni dans un message ou une capture
  d'écran.
- Préférez `DISCORD_BOT_TOKEN_FILE` à `DISCORD_BOT_TOKEN` : le token n'apparaît alors ni dans
  l'historique du terminal, ni parmi les variables des autres programmes.
- `--webhooks` affiche des adresses secrètes. Ne l'utilisez pas là où la sortie est enregistrée.

**Si un secret a fuité**, effacer le message ne suffit pas. Pour un token, cliquez sur **Reset Token**
dans le portail des développeurs. Pour un webhook, supprimez-le dans les paramètres du salon, puis
relancez `--installer` avec `--webhooks`.

## Les permissions du bot

Le kit ne demande pas « Administrateur ». Pendant l'installation, il lui faut toutes les permissions
qu'il règle pour vos rôles : Discord interdit à un bot de donner ce qu'il n'a pas.

**Après l'installation, vous pouvez en retirer.** Le bot permanent n'a besoin que de celles-ci :

- Voir les salons
- Envoyer des messages
- Voir les anciens messages
- Intégrer des liens
- Gérer les rôles
- Créer une invitation

Remettez les autres avant de relancer `--installer` : le kit vous dira lesquelles.

## Ce que le kit règle

- `@everyone` ne voit que les salons ouverts à tous. Il perd les droits d'administration, d'invitation
  et de mention générale sur **tout** le serveur. Ses autres droits sont conservés.
- Le niveau de vérification du serveur passe au moins à « Moyen ».
- Le rôle de direction ne reçoit pas « Administrateur » si le bot ne l'a pas. Cochez la case vous-même
  si vous le voulez ; le kit ne la retire pas.
- Le bot ne change jamais le statut du propriétaire, d'un administrateur, du staff ou d'un autre bot.
- Seule `/alerte` mentionne quelqu'un, et un seul rôle.

## Ce que le kit ne peut pas empêcher

- Le propriétaire et les administrateurs voient tous les salons, quels que soient les accès.
- Vos anciens salons gardent leurs accès. Vérifiez-les vous-même.
- Discord dispense de la vérification un membre qui a un rôle. Or chaque arrivant reçoit celui de
  candidat : ne laissez dans les salons de candidature rien de sensible.
- Arrêté, le bot ne note rien. Les départs survenus entre-temps n'apparaissent pas au journal.

## Vos données

Le bot n'enregistre rien sur votre machine. Le journal, dans Discord, contient les pseudos et les
identifiants des arrivants et des partants : réservez-le au staff.

Le kit ne se connecte jamais au jeu et n'y automatise rien.
