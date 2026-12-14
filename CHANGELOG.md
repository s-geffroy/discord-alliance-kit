# Versions

Le kit suit [SemVer](https://semver.org/lang/fr/). Avant la version 1.0.0, le format de la
configuration peut changer.

## 0.2.0rc3

Version candidate.

- Le kit configure un serveur neuf : la pause de la version 0.2.0rc2 est retirée, et l'installation
  prévient si le serveur a déjà des membres.

## 0.2.0rc2

Version candidate.

- L'installation fait une pause après la création des rôles, pour les donner dans Discord avant que les
  accès des salons ne changent.

## 0.2.0rc1

Version candidate : à essayer sur un serveur de test.

- Installation sur Discord (`--installer`, `--run`), avec ou sans « Administrateur » pour le bot.
- Bot permanent (`--bot-only`) : accréditations, invitations, spécialités, alertes, arrivées, départs.
- `--lien-bot` affiche l'adresse d'invitation avec les permissions exactes.
- `--webhooks`, `--icon`, `--battement` et arrêt propre sur SIGTERM.
- Token lu dans un fichier (`DISCORD_BOT_TOKEN_FILE`) ou une variable (`DISCORD_BOT_TOKEN`).
- Configuration : noms des commandes (`commandes`) et libellés de `/specialite`.
- Le conseil reçoit « Épingler des messages », que Discord a séparé de « Gérer les messages ».

## 0.1.0

Non publiée : lecture et vérification de la configuration, plan hors ligne (`--plan`).
