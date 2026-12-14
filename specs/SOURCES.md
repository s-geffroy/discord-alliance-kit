# Sources de la spécification

État au 2026-12-14. Voir [SPEC.md](SPEC.md).

## Documents de cadrage (privés)

Ils contiennent des données propres à une alliance : ni leur contenu ni leurs liens ne figurent ici.
Le responsable du projet en tient la liste dans la mémoire privée du projet.

- mémoire du projet, version du 2026-12-14T12:52Z ;
- dossier d'implémentation ;
- script de référence v1.0.

## Sources publiques du cadrage

Reprises du dossier d'implémentation. Elles n'ont pas été relues pour cette spécification, sauf
mention contraire.

| Source | Usage |
|---|---|
| https://npmjs.com/package/ogame-api | client de l'API publique, référence |
| https://forum.origin.ogame.gameforge.com/forum/thread/330-question-about-statistic-api/ | API de statistiques et API réservée |
| https://ogame.fandom.com/wiki/External_Tools | inventaire d'outils externes |
| https://github.com/ogame-tbot/TBot | **exclu** : automatise le compte |
| https://github.com/leunamd/ogame | **exclu** : automatise le compte |
| https://github.com/meloos/pyogame | **exclu** : automatise le compte |
| https://discordbotlist.com/bots/spypasta/upvote | bot Discord examiné, non retenu |
| https://github.com/Army-py/OgameBot | bot Discord examiné, non retenu |

## Sources ajoutées lors des vérifications du 2026-12-14

| Source | Ce qu'elle établit |
|---|---|
| https://forum.origin.ogame.gameforge.com/forum/thread/44-ogame-api/ | fichiers, fréquences, `?toJson=1`, API réservée |
| https://s1-en.ogame.gameforge.com/api/serverData.xml | sondage direct : réglages d'univers |
| https://s1-en.ogame.gameforge.com/api/players.xml | sondage direct : statuts combinés |
| https://gist.github.com/psmolak/409d038fb4a9157aecf25c84110d5b55 | types de classement ; document communautaire |
| https://github.com/alaingilbert/ogame | recoupement des formules de vol (voir ci-dessous) |
| https://docs.discord.com/developers/topics/permissions.md | hiérarchie des rôles, `PIN_MESSAGES` |
| https://docs.discord.com/developers/resources/message.md | limite de 2 000 caractères, épinglage |
| https://docs.discord.com/developers/change-log.md | séparation de `PIN_MESSAGES`, date d'effet |
| https://pages.github.com/versions.json | versions et greffons de GitHub Pages |

L'univers `s1-en` a servi de terrain neutre pour le sondage. Il n'a aucun lien avec une alliance
utilisatrice du kit.

Le dépôt `alaingilbert/ogame` (ogamed) automatise le jeu : il est **exclu** comme dépendance. Ses
formules ont été lues pour comparaison. Aucun code n'en est repris.

## À trouver avant de coder

- Au moins dix cas de référence pour le calculateur, relevés en jeu ou dans un simulateur reconnu.
- Une source datée pour la table des vaisseaux. La page
  https://ogame.fandom.com/wiki/Distance est une piste ; elle a refusé l'accès automatique (403).
- Le sens exact du statut `o`.
