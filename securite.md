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
dans le portail des développeurs, mettez le nouveau dans votre fichier et relancez le bot. Cherchez
ensuite dans le journal d'audit de Discord les rôles, invitations et webhooks que le bot aurait créés. Pour un webhook, supprimez-le dans les paramètres du salon, puis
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

**Placez aussi le rôle du bot juste sous ceux du staff**, mais au-dessus des autres rôles de l'alliance.
Sans cela, une personne qui vole le token peut se donner le rôle de direction, et devenir
administratrice si vous avez coché cette case. Deux conséquences :

- le staff choisit ses spécialités à la main, dans les réglages du serveur ;
- remontez le rôle du bot tout en haut avant de relancer `--installer`.

## Ce que le kit règle

- `@everyone` ne voit que les salons ouverts à tous. Sur **tout** le serveur, il ne peut plus
  inviter, mentionner tout le monde, expulser, bannir ou exclure, ni gérer le serveur, les salons, les
  rôles, les messages, les fils et les webhooks. Ses autres droits sont conservés.
- Les droits des rôles existants du même nom que ceux du fichier sont remplacés. Le kit l'annonce avant.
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
- Le staff peut supprimer des lignes du journal du bot. Le journal d'audit de Discord fait foi.
- Arrêté, le bot ne note rien. Les départs survenus entre-temps n'apparaissent pas au journal.

## Vos données

Le bot n'enregistre rien sur votre machine. Le journal, dans Discord, contient les pseudos et les
identifiants des arrivants, des partants, des joueurs dont le statut change, et des auteurs
d'invitations et d'alertes. Réservez-le au staff. Rien n'y est effacé automatiquement.

Le kit ne se connecte jamais au jeu et n'y automatise rien.
