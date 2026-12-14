# Plan de l'étape 1 : moteur piloté par YAML, validation et `--plan`

Validé et réalisé le 2026-12-14 ; revues de code et de sécurité traitées. Spécification : [SPEC.md](SPEC.md), § 4, 5, 6 et 14.

**But :** tirer du script v1.0 un paquet Python qui lit une configuration YAML, la valide, affiche
le plan du serveur et calcule les permissions, sans rien perdre du comportement d'origine.

**Principe :** trois modules sans réseau ni Discord (configuration, permissions, plan) et une ligne
de commande. Le script v1.0 sert de témoin, hors du dépôt public.

**Technique :** Python 3.12, PyYAML, `discord.py>=2.6,<3`, pytest.

## Périmètre

| Dans l'étape 1 | À l'étape 2 |
|---|---|
| schéma YAML complet et validation | écriture sur un serveur Discord |
| `--plan` | commandes, événements, journal, invitations |
| permissions calculées (rôles, catégories, salons) | relecture des permissions après écriture |
| exemple neutre, licence, tests | SIGTERM, battement, `--webhooks`, `--icon` |

À la fin de l'étape 1, « aucune perte » est donc prouvé pour le **plan**, les **permissions** et les
**guides**. La preuve pour l'installation et le bot se fait à l'étape 2, avec un faux client Discord.

## Contraintes

- Dépôt public : aucune donnée d'une alliance réelle, même dans un commit intermédiaire.
- Aucun accès au jeu. TBot, ogamed et pyogame sont exclus.
- `app.yaml` ne change pas. `compose.yaml` reçoit un seul service, `tests`.
- Aucun `.github/workflows/`, aucune installation sur l'hôte.
- Aucun `git push` sans accord explicite.

## 1. Arborescence

```
pyproject.toml                        paquet, dépendances, commande discord-alliance-kit
LICENSE                               MIT
src/discord_alliance_kit/
  __init__.py                         version
  configuration.py                    lecture, validation, objets typés
  permissions.py                      droits calculés
  plan.py                             rendu du plan
  cli.py                              ligne de commande
exemples/alliance-exemple.yaml        configuration neutre complète
tests/
  Dockerfile, requirements.txt        image de test, versions figées
  donnees/plan_exemple.txt            sortie attendue, écrite à la main
  test_configuration.py  test_permissions.py  test_plan.py
  test_cli.py  test_depot.py  test_reference_v1.py
.dockerignore
.reference/                           témoin v1.0, ignoré par Git
```

**Cohabitation avec Jekyll.** Ajouts à `exclude:` de `_config.yml`, sans rien retirer : `src/`,
`tests/`, `exemples/`, `pyproject.toml`, `LICENSE`, `CHANGELOG.md`. Jekyll ignore déjà les fichiers
dont le nom commence par un point.

`test_depot.py` protège cette règle : toute entrée de la racine doit être exclue, masquée, ou
figurer dans la liste des fichiers du site (`index.md`, `404.html`, `_config.yml`, `_posts`,
`assets`). Un nouveau dossier oublié fait échouer les tests avant d'être publié.

## 2. Schéma YAML

| Clé | Contenu | Règles principales |
|---|---|---|
| `alliance` | `nom`, `tag` | nom du serveur : `[TAG] nom`, 100 caractères au plus |
| `univers` | `s<numéro>-<pays>` | format contrôlé, aucun appel réseau |
| `langue`, `fuseau` | `fr`, `Europe/Paris` | seule `fr` au début ; fuseau IANA valide |
| `roles[]` | `cle`, `nom`, `couleur` | du plus bas au plus haut ; uniques ; `everyone` réservé |
| `fonctions` | `candidat`, `invite`, `membre`, `conseil`, `direction`, `alerte`, `specialites[]` | rôles existants ; ordre des rangs respecté |
| `categories[]` | `nom`, `salons[]` | 50 salons au plus par catégorie |
| `salons[]` | `nom`, `type`, `sujet`, `acces[]`, `lecture_seule`, `guide` | `texte` ou `vocal` ; un vocal n'a ni sujet ni guide |
| `bot` | `salon_invitation`, `salon_journal`, `salon_alerte`, `salons_webhooks[]` | salons existants ; journal réservé au staff |
| `textes` | messages du bot à personnaliser | clés connues ; textes neutres par défaut |
| `modules` | `fiches`, `inactifs`, `classement`, `operations`, `ghosting` | `actif`, salon cible, réglages |

- `acces` accepte `tous`, `interne`, `staff`, `candidat` et `invite`. Une spécialité y est refusée.
- La section `bot` est nouvelle : dans le v1.0, ces salons sont écrits en dur dans le code.
- Un module actif est validé, puis signalé « pas encore disponible » sur la sortie d'erreur.

La validation est écrite à la main, avec des classes typées. Les messages sont ainsi en français,
pour des non-développeurs, et toutes les erreurs sortent en une fois :

```
roles[2].couleur : « bleu » n'est pas une couleur. Attendu : "#3498DB", entre guillemets.
```

## 3. Preuve de non-régression

**Le témoin.** Le script v1.0 a été téléchargé hors du dépôt et son `--plan` fonctionne hors ligne
(37 lignes). Pour les tests, `.reference/` reçoit le script et une configuration équivalente, car
le conteneur ne voit que le répertoire du projet. Quatre barrières l'empêchent d'être publié :
`.gitignore`, `.dockerignore`, le point initial que Jekyll ignore, et un contrôle de
`git ls-files` avant chaque commit. La configuration équivalente est aussi déposée sur Drive.

**Tests contre le témoin** (`test_reference_v1.py`) :

1. `--plan` : sortie identique **octet pour octet**.
2. Salons : les fonctions `overwrite` et `role_permissions` du v1.0 sont extraites de son code et
   exécutées. Leur résultat doit égaler celui du kit pour les 15 salons, les 5 catégories et les
   7 rôles.
3. Guides : texte et marqueur identiques pour les 13 salons texte.

Sans `.reference/`, ces tests sont **ignorés avec un message visible**, jamais comptés comme réussis.

**Tests publics**, sur l'exemple neutre : plan attendu et table des droits écrits à la main. Ils
fixent les cas particuliers du v1.0 :

- le candidat ne peut pas joindre de fichier, même dans un salon ouvert à tous (cas absent du v1.0) ;
- en lecture seule, seul le staff écrit ;
- dans un salon ouvert à tous, le staff reçoit des droits propres ;
- une catégorie est réservée au staff par défaut, avec des droits vocaux si tous ses salons sont
  vocaux ;
- une spécialité n'apparaît dans aucun droit de salon.

## 4. Service de test

Un seul service dans `compose.yaml`, sur le modèle de `tex` :

```yaml
services:
  tests:
    build: {context: ., dockerfile: tests/Dockerfile}
    profiles: ["cli"]
    working_dir: /work
    volumes: [".:/work:ro"]
    user: "1009:1009"
    network_mode: none
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    environment: {HOME: /tmp, PYTHONPATH: /work/src, PYTHONDONTWRITEBYTECODE: "1"}
    deploy: {resources: {limits: {cpus: "1.0", memory: 512M, pids: 256}}}
```

- Image `python:3.12.16-slim-trixie`, dépendances figées dans `tests/requirements.txt`.
- Le dépôt est monté en **lecture seule** : un test ne peut pas le modifier.
- Aucun réseau ni droit superflu, depuis la revue de sécurité.
- Le service n'est pas déclaré dans `app.yaml` et ne démarre jamais seul.
- Commande : `sudo appctl run tests pytest`. Après un changement de dépendance :
  `sudo appctl build tests`.

## 5. Tâches

Chaque tâche suit le cycle test en échec, code, test réussi, puis commit local.

### Tâche 1 : socle

Fichiers : `LICENSE`, `pyproject.toml`, `__init__.py`, `tests/Dockerfile`, `requirements.txt`,
`test_depot.py`, `compose.yaml`, `_config.yml`, `.gitignore`, `.dockerignore`.

- `test_depot.py` échoue d'abord sur les exclusions manquantes, puis passe.
- `sudo appctl validate` réussit ; `sudo appctl up` ne démarre rien ; `sudo appctl run tests pytest`
  fonctionne.

### Tâche 2 : configuration

Produit, dans `configuration.py` :

- `analyser(texte: str) -> Configuration` et `charger(chemin: Path) -> Configuration` ;
- `ErreurConfiguration`, avec `erreurs: list[str]` ;
- `Configuration.nom_serveur`, et `Salon.roles_acces: tuple[str, ...]`, l'accès développé en clés.

Un test par règle du § 2, plus le refus d'un token ou d'une URL de webhook. Le message d'erreur ne
répète jamais la valeur suspecte. `exemples/alliance-exemple.yaml` est valide.

### Tâche 3 : plan et ligne de commande

Produit `rendre_plan(config: Configuration) -> str` et `main(argv: list[str] | None) -> int`.

- Commande : `discord-alliance-kit --config FICHIER --plan`.
- Code 0 si tout va bien, 2 si la configuration est refusée.
- Un test bloque le réseau, l'import de `discord` et retire le token : `--plan` fonctionne encore.
- La sortie est identique au témoin.

### Tâche 4 : permissions et guides

Produit, dans `permissions.py` :

- `droits_salon(config, salon) -> dict[str, dict[str, bool]]` ;
- `droits_categorie(config, categorie) -> dict[str, dict[str, bool]]` ;
- `droits_role(config, cle) -> frozenset[str]`.

Et, dans `plan.py`, `rendre_guide(config, salon) -> str`. Les tests publics et ceux du témoin
passent.

### Tâche 5 : revue et clôture

- Revue de code et revue de sécurité ; corrections.
- Installation du paquet dans un environnement neuf du conteneur, puis `--plan` sur l'exemple.
- Recherche de données d'alliance et de secrets dans tous les commits non poussés.
- `README.md` : usage du kit et commande de test. Mémoire Drive mise à jour.

## 6. Cas pièges à tester

1. **Couleur sans guillemets.** `couleur: #3498DB` est lu comme un commentaire, donc vide. Le message
   doit suggérer les guillemets.
2. **Heure sans guillemets.** `heure: 12:30` devient le nombre 750 en YAML 1.1. Même aide.
3. **Clé en double.** PyYAML garde la dernière sans prévenir : il faut un refus.
4. **Nom de salon texte avec majuscules ou espaces.** Discord le transforme, et une relance ne le
   retrouverait plus. Le refuser et proposer la forme correcte.
5. **Fichier vide, absent ou qui n'est pas en UTF-8.** Une phrase claire, sans trace Python.

## 7. Agents et skills

| Moment | Agent | Skills |
|---|---|---|
| Plan (fait) | session principale | `writing-plans` |
| Tâches 1 à 4 | session principale | `test-driven-development`, `systematic-debugging` si un test résiste |
| Avant chaque commit | session principale | `verification-before-completion` |
| Tâche 5, code | `engineering-code-reviewer` | `requesting-code-review`, puis `receiving-code-review` |
| Tâche 5, secrets et droits | `security-secrets-credential-engineer` | `security-audit`, limité aux changements |
| Tâche 5, README | `engineering-technical-writer` | `copy-editing` |
| Avant le push | `engineering-git-workflow-master` | `finishing-a-development-branch` |

Les tâches 1 à 4 dépendent étroitement les unes des autres : les confier à plusieurs agents
coûterait plus qu'il ne rapporterait. Les agents servent aux relectures indépendantes.
`engineering-backend-architect` est gardé pour l'étape 2. Les agents de contenu, SEO, interface et
accessibilité attendent la page de documentation.

## 8. Avant le premier push

1. Fait : les commits portent l'adresse noreply de GitHub.
2. Compléter les licences des agents et skills repris de tiers, ou les retirer du dépôt public.
3. Remplacer `CHANGEME` et la description provisoire dans `_config.yml`, et relire la page d'accueil.
4. Accord explicite, puis push ; vérifier que `/src/`, `/tests/` et `/exemples/` répondent 404.
