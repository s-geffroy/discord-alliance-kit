# Plan de l'étape 2 : installation sur Discord et bot

Validé le 2026-12-14, avec les trois recommandations du § 1. Tâches 1 à 7 réalisées ; revues de la
tâche 8 traitées. Restent la publication de `v0.2.0rc1` et l'essai réel (tâche 9). Spécification : [SPEC.md](SPEC.md), § 5, 6, 7, 11 et 16.

**But :** installer la structure sur un vrai serveur Discord, puis faire tourner le bot, avec tous les
garde-fous de la spécification et sans exiger Administrator.

**Principe :** les droits et la structure restent calculés par les modules purs de l'étape 1. Trois
nouveaux modules parlent à Discord : installation, bot, exécution. Les tests tournent contre un faux
serveur qui applique les règles de Discord. Un vrai serveur de test valide ensuite le tout.

## Périmètre

| Dans l'étape 2 | Plus tard |
|---|---|
| `--installer`, `--run`, `--bot-only`, `--webhooks`, `--icon` | modules OGame (étapes 3 à 5) |
| commandes de base, arrivées, départs, journal | état dans `/state`, un dossier par serveur (étape 4) |
| token par fichier, battement, arrêt propre | image Docker publiée |
| permissions minimales du bot | autres langues que le français |

Le bot de l'étape 2 n'a rien à conserver entre deux démarrages : il relit tout sur Discord.

## Contraintes

- Dépôt public et générique : exemples fictifs seulement, aucun token, aucune URL de webhook.
- Aucun accès au jeu. TBot, ogamed et pyogame restent exclus.
- `compose.yaml` et `app.yaml` ne changent pas : les tests restent sans réseau.
- Ni push ni tag sans accord explicite.

## 1. Décisions

### D1. Se passer d'Administrator

Faits vérifiés dans la documentation de Discord : un bot ne peut accorder ou refuser que des
permissions qu'il possède, et il ne peut modifier que des rôles placés sous le sien.

**Les deux modes sont permis.**

- **Sans Administrator (conseillé et documenté) :** le bot reçoit une liste précise de permissions. Le
  rôle `direction` est créé avec les mêmes droits que `conseil`. Le propriétaire coche lui-même
  Administrator s'il le souhaite ; le kit le lui rappelle, et ne retire jamais cette case.
- **Avec Administrator :** le rôle `direction` reçoit Administrator.

### D2. Épinglage par le conseil

« Gérer les messages » permettait autrefois d'épingler ; Discord a séparé les deux. Le conseil reçoit
donc aussi `pin_messages`.

### D3. Essai sur un vrai serveur

Ce dépôt n'a ni secret ni service connecté. Une version candidate
`v0.2.0rc1` est publiée, puis installée ailleurs sur un **serveur de test**. La version `v0.2.0`
ne sort qu'après cet essai.

## 2. Configuration : ajouts

| Clé | Contenu |
|---|---|
| `commandes` (facultatif) | nom de chaque commande : `membre`, `invite`, `candidat`, `invitation`, `specialite`, `alerte` |
| `textes` | libellés « aucune » et « toutes » de `/specialite` |

Les noms de commandes suivent les règles de Discord : 1 à 32 caractères, en minuscules, sans espace, et
tous différents. `/specialite` propose chaque spécialité, « aucune » et « toutes » ; Discord limite ces
choix à 25, donc 23 spécialités au plus. Une configuration de l'étape 1 reste valide.

## 3. Permissions du bot

| Usage | Permissions |
|---|---|
| Bot permanent | voir les salons, écrire, lire l'historique, gérer les rôles, créer des invitations |
| Installation, en plus | gérer le serveur, gérer les salons, épingler, et toute permission que le kit règle pour un rôle |
| `--webhooks`, en plus | gérer les webhooks |

- La liste est **calculée** à partir de `permissions.py`. Un test échoue si le kit règle une permission
  que le bot ne demande pas.
- Avant toute écriture, l'installation compare les droits du bot à cette liste et nomme ce qui manque,
  avec les mots affichés par Discord.
- `--lien-bot IDENTIFIANT` affiche l'adresse d'invitation du bot, avec les bonnes permissions.
- Dans chaque salon et catégorie, le rôle du bot reçoit un accès propre, posé **dans la même requête**
  que la fermeture à `@everyone`. Sinon, le bot s'enfermerait dehors.
- `/alerte` mentionne un rôle non mentionnable. Le bot reçoit le droit de mention dans le seul salon
  d'alerte ; `AllowedMentions` limite toujours la mention à ce rôle.
- `@everyone` : les droits d'administration, d'invitation et de mention sont retirés, les autres
  conservés.
- Salons vocaux : voir, se connecter et parler sont réglés. Partage d'écran et messages suivent les
  réglages du serveur, ce que la documentation signale.

## 4. Ligne de commande

| Élément | Comportement |
|---|---|
| `--plan`, `--installer`, `--run`, `--bot-only`, `--lien-bot` | un seul mode à la fois |
| `--guild-id` ou `DISCORD_GUILD_ID` | obligatoire pour toute connexion ; refus si les deux diffèrent |
| `DISCORD_BOT_TOKEN_FILE` ou `DISCORD_BOT_TOKEN` | refus si les deux sont définis ; aucune saisie, aucune option |
| `--yes` | remplace la saisie d'`INSTALLER` ; obligatoire sans terminal |
| `--battement FICHIER` | fichier touché toutes les 30 s **tant que Discord répond** |

Codes de sortie : 0 réussite, 1 échec sur Discord, 2 configuration ou usage refusé. Le token n'apparaît
jamais dans un message ni dans une trace.

## 5. Preuves

**Faux serveur** (`tests/faux_discord.py`). Il garde rôles, salons et messages en mémoire, et refuse
comme Discord : permission absente, hiérarchie, salon invisible, droit que le bot n'a pas, limites. Il
enregistre chaque écriture.

1. **État attendu.** Sur un faux serveur vide, l'installation de l'exemple neutre donne exactement les
   rôles, salons, droits et guides calculés par les modules purs.
2. **Relance.** Une seconde installation ne crée rien et ne supprime rien.
3. **Coupure.** L'installation est interrompue après chaque écriture, l'une après l'autre. La relance
   aboutit toujours au même état, sans doublon.
4. **Permissions minimales.** L'installation complète réussit avec la liste du § 3 seulement. Retirer
   une seule permission donne un refus clair, avant toute écriture.
5. **Serveur déjà utilisé.** Les salons, rôles et messages étrangers au kit sont intacts. Un doublon ou
   un rôle mal placé arrête tout avant la première écriture.

**Limite :** un faux serveur ne prouve que ce que l'on sait de Discord. L'essai réel (D3) reste
obligatoire avant `v0.2.0`.

## 6. Tâches

Cycle test en échec, code, test réussi, commit local.

1. **Configuration et droits** : `commandes`, textes, droits du bot, de `@everyone` et du conseil.
   Modifie `configuration.py` et `permissions.py`.
2. **Environnement** (`environnement.py`) : `lire_token(env) -> str`, `lire_serveur(option, env) -> int`,
   et les nouveaux modes de `cli.py`.
3. **Faux serveur et installation** (`installation.py`) : `controler(serveur, config)`, sans écriture,
   puis `installer(serveur, config, options)`. Preuves 2 à 5.
4. **Bot** (`bot.py`) : les six commandes, arrivées, départs, rattrapage des arrivants, journal. Un test
   par garde-fou du § 6 de la SPEC : hiérarchie, rôles conservés, mention unique, délai de 60 s.
5. **Exécution** (`execution.py`) : connexion, battement, SIGTERM, messages d'erreur clairs (token
   refusé, intention « Server Members » absente, serveur introuvable).
6. **Relecture des preuves** : introduire des défauts volontaires et vérifier qu'ils sont détectés.
7. **Documentation** : pages du site pour créer l'application Discord, installer, configurer et protéger
   ses secrets ; `CHANGELOG.md`.
8. **Revues et version candidate** : code, puis sécurité ; corrections ; accord ; push et `v0.2.0rc1`.
9. **Essai réel**, corrections, puis `v0.2.0` après un nouvel accord.

## 7. Cas pièges à tester

1. **Rôle du bot trop bas.** C'est l'erreur la plus probable : le message dit quel rôle déplacer, et où.
2. **Token entouré d'espaces ou d'un retour à la ligne** dans le fichier : accepté après nettoyage.
3. **Reconnexion.** Discord renvoie parfois `on_ready` : aucune commande ni aucun rattrapage en double.
4. **Salon renommé ou supprimé pendant que le bot tourne.** La commande répond clairement et le bot
   continue.
5. **Arrivant qui repart avant d'avoir son rôle**, ou compte protégé : noté au journal, sans arrêt.

## 8. Agents et skills

| Moment | Agent | Skills |
|---|---|---|
| Avant la tâche 1 | `engineering-backend-architect`, relecture de ce plan | `writing-plans` |
| Tâches 1 à 6 | session principale | `test-driven-development`, `systematic-debugging` |
| Tâche 7, textes | `engineering-technical-writer` | `copy-editing` |
| Tâche 7, pages | `testing-accessibility-auditor` | `webapp-testing` |
| Tâche 8, code | `engineering-code-reviewer` | `requesting-code-review`, `receiving-code-review` |
| Tâche 8, secrets et droits | `security-secrets-credential-engineer` | `security-audit`, limité aux changements |
| Tâches 8 et 9, versions | `engineering-git-workflow-master` | `changelog-generator`, `finishing-a-development-branch` |

## 9. Ce que le responsable du projet doit fournir

1. Son accord sur D1, D2 et D3.
2. Avant la tâche 9 : un serveur Discord de test et une application Discord distincte de celle du vrai
   serveur. Il saisit lui-même le token, jamais dans une conversation.
3. Son accord avant chaque push et chaque version.
