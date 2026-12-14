# discord-alliance-kit

Preparez le serveur Discord de votre alliance OGame a partir d'un seul fichier
de configuration : roles, categories, salons, permissions et guides epingles.

Le kit s'adresse aux createurs d'alliance, meme sans experience du
developpement. Vous decrivez votre serveur dans un fichier texte au format YAML.
Le kit le verifie, vous montre la structure obtenue, puis la cree sur Discord.

## Ou en est le projet

Version candidate `0.2.0rc3`. **Essayez-la d'abord sur un serveur Discord de
test.** Le guide complet est sur le
[site de documentation](https://s-geffroy.github.io/discord-alliance-kit/).

| Fonction | Etat |
|---|---|
| Verifier votre fichier de configuration | disponible |
| Afficher le plan du serveur, hors ligne (`--plan`) | disponible |
| Creer la structure sur Discord (`--installer`) | a l'essai |
| Bot : accreditations, invitations, alertes (`--bot-only`) | a l'essai |
| Modules OGame : fiches, inactifs, classement, operations, ghosting | prevu |

Aucune version stable n'est publiee. Le format du fichier peut encore changer.

Le bot ne se connecte jamais au jeu et n'y automatise rien. Les donnees du
jeu viendront de l'API publique d'OGame, en lecture seule.

## Essayer le plan

Vous n'avez besoin ni d'un bot, ni d'un token, ni d'un serveur Discord. Une fois
le kit installe, le plan se calcule sur votre ordinateur, sans connexion.

**Il vous faut** [Python 3.12 ou plus](https://www.python.org/downloads/) et
[Git](https://git-scm.com/downloads).

1. Ouvrez un terminal et installez le kit :

   ```bash
   pip install git+https://github.com/s-geffroy/discord-alliance-kit@v0.2.0rc3
   ```

2. Telechargez
   [l'exemple fictif](https://github.com/s-geffroy/discord-alliance-kit/blob/main/exemples/alliance-exemple.yaml)
   et enregistrez-le sous le nom `mon-alliance.yaml`.

3. Dans le terminal, placez-vous dans le dossier de ce fichier, puis lancez :

   ```bash
   discord-alliance-kit --config mon-alliance.yaml --plan
   ```

4. Modifiez le fichier avec un editeur de texte, puis relancez la commande.
   Les commentaires de l'exemple expliquent les principaux reglages.

Le plan liste les roles, puis les salons de chaque categorie. Extrait obtenu
avec l'exemple :

```
Accueil
  # regles | everyone | lecture seule
  # candidatures | nouveau, adjoint, chef
  # diplomatie | visiteur, adjoint, chef
```

Chaque ligne donne le salon, puis les roles qui y ont acces. `everyone` designe
tous les membres du serveur Discord.

**Si le fichier contient une erreur**, le kit affiche la liste des points a
corriger, sans afficher de plan. **Si vous lisez « Modules pas encore
disponibles »**, c'est normal : les modules sont acceptes dans le fichier, mais
ils ne font encore rien.

## Proteger vos secrets

Le token d'un bot en donne le controle. L'URL d'un webhook permet a quiconque la
connait de publier dans votre salon.

- N'ecrivez jamais de token ni d'URL de webhook dans le fichier YAML. Le kit
  refuse le fichier s'il en reconnait un.
- N'en publiez jamais dans un ticket, un message ou une capture d'ecran.
- Si un secret a fuite, revoquez-le tout de suite dans Discord. Effacer le
  message ne suffit pas.
- Gardez la configuration de votre alliance hors de ce depot : il est public,
  historique compris.

## Obtenir de l'aide

Posez votre question ou signalez un bogue dans les
[tickets GitHub](https://github.com/s-geffroy/discord-alliance-kit/issues).
Un serveur Discord de support est prevu ; il n'existe pas encore.

## Contribuer

La [specification](specs/SPEC.md) decrit le comportement attendu et l'ordre de
realisation. Ecrivez le test avant le code. N'utilisez que des donnees fictives :
ni nom d'alliance, ni pseudo, ni coordonnees reels.

Sur le VPS du projet, les tests tournent dans un conteneur jetable :

```bash
sudo appctl run tests pytest
```

Apres un changement de `tests/requirements.txt` ou de `tests/Dockerfile`,
reconstruisez d'abord l'image. `appctl build` ignore les services a profil : il
faut un compte qui a acces a Docker.

```bash
docker compose --profile cli build tests
```

Pour essayer la commande sans installer le paquet :

```bash
sudo appctl run tests python -m discord_alliance_kit --config exemples/alliance-exemple.yaml --plan
```

Aucun service ne tourne sur ce VPS. `tests` est un outil lance a la demande.

### Organisation du depot

```
src/discord_alliance_kit/   code du kit
tests/                      tests et image Docker de test
exemples/                   configuration fictive a copier
specs/                      specification, sources et plans
pyproject.toml              paquet Python : version minimale, dependances
compose.yaml, app.yaml      outil de test et declaration pour le VPS

_config.yml                 reglages du site Jekyll
CHANGELOG.md                versions
index.md, 404.html, installation.md, configuration.md, securite.md
                            pages du site
_includes/                  en-tete et menu, a la place de ceux du theme minima
_posts/                     articles : AAAA-MM-JJ-titre.md
_drafts/                    brouillons, non publies (a creer au besoin)
assets/                     images et fichiers joints du site
```

## Site de documentation

Le depot contient aussi le site de documentation, un site Jekyll construit par
GitHub Pages. Une nouvelle page s'ajoute a `menu:` dans `_config.yml`.

### Activer le site

1. Sur GitHub, ouvrez **Settings > Pages**.
2. Choisissez *Deploy from a branch*, puis `main` et `/ (root)`.

Pour un domaine personnalise, configurez le DNS, puis saisissez le domaine dans
**Settings > Pages**. Videz alors `baseurl`. Ne creez pas le fichier `CNAME` a
la main. Voir
[la documentation de GitHub](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site).

### Publier

Un `git push` sur `main` rend le code public. Une fois Pages active, il met aussi
le site a jour en une a deux minutes. Les echecs de construction s'affichent dans
l'onglet **Actions** du depot. N'ajoutez pas de workflow GitHub Actions.

Un article porte cet en-tete :

```markdown
---
layout: post
title: "Titre de l'article"
date: 2026-12-14
categories: [notes]
---
```

### Limites de Jekyll sur GitHub Pages

- La version est Jekyll 3.10. Les recettes pour Jekyll 4 peuvent echouer.
- Seuls les greffons de la
  [liste blanche](https://pages.github.com/versions.json) sont charges. Le
  dossier `_plugins/` est ignore sans avertissement.
- Pour changer de theme, utilisez `remote_theme:`.
- Tout fichier place a la racine est publie sur le site, sauf s'il figure dans
  `exclude:` de `_config.yml`. Un test verifie cette liste.

## Licence

[MIT](LICENSE). Les agents et skills de `.claude/` repris de tiers gardent leur
licence d'origine : voir [.claude/LICENCES](.claude/LICENCES/README.md).
