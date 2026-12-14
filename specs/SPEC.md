# Spécification de discord-alliance-kit

Version du 2026-12-14. Sources et liens : [SOURCES.md](SOURCES.md).

Chaque point important porte un statut :

- **[DÉCISION]** : validé par le responsable du projet ;
- **[PROPOSITION]** : recommandation, à confirmer ;
- **[VÉRIFIÉ]** : contrôlé le 2026-12-14, source dans SOURCES.md ;
- **[À VÉRIFIER]** : hypothèse à contrôler avant de coder.

Sans mention, une exigence vient du cadrage du projet. « Script v1.0 » désigne le script de
référence cité dans SOURCES.md : il n'est pas copié dans ce dépôt.

## 1. Objet

discord-alliance-kit installe et anime le serveur Discord d'une alliance OGame. Il s'adresse aux
créateurs d'alliance, y compris à ceux qui ne sont pas développeurs.

Il fait trois choses :

1. créer la structure du serveur : rôles, catégories, salons, permissions, guides épinglés ;
2. afficher des données du jeu tirées de l'API publique d'OGame, en lecture seule ;
3. aider à la coordination : opérations groupées et calculateur de ghosting (mise à l'abri de la
   flotte pendant l'absence du joueur).

Le bot ne se connecte jamais au jeu et n'y automatise rien.

## 2. Décisions

- **[DÉCISION]** Nom `discord-alliance-kit`, licence MIT, dépôt public dès le premier commit.
- **[DÉCISION]** Rien ne tourne sur le VPS de développement. Le dépôt porte le code, et GitHub
  Pages publie la documentation.
- **[DÉCISION]** Cinq fonctions s'ajoutent à l'installation : fiches, inactifs, classement
  quotidien, opérations AG/lune, calculateur de ghosting. La dernière est la plus attendue.
- **[DÉCISION]** Le moteur est générique. La configuration d'une alliance réelle vit dans un autre
  dépôt, qui utilise une version taguée du kit sans en copier le code.
- **[DÉCISION]** Le kit est entièrement piloté par un fichier YAML.

## 3. Confidentialité du dépôt

Le dépôt est public, et son historique Git aussi. Un secret ou une donnée retirés dans un commit
ultérieur restent lisibles.

N'y entrent jamais, même dans un commit intermédiaire :

- un token de bot ou une URL de webhook ;
- les données d'une alliance réelle : nom, tag, univers, rôles, salons, textes des guides ;
- des coordonnées de jeu ou des pseudos réels, y compris dans les fichiers de test.

Les exemples sont fictifs. Les fichiers XML de test sont écrits à la main ou anonymisés avant leur
premier commit.

## 4. Configuration YAML

### 4.1 Contenu

| Section | Rôle |
|---|---|
| `alliance` | nom et tag |
| `univers` | identifiant du serveur de jeu (forme `s<numéro>-<pays>`) |
| `langue`, `fuseau` | langue des textes, fuseau des tâches planifiées |
| `roles` | clé, nom, couleur, du rang le plus bas au plus haut |
| `fonctions` | lien entre les fonctions du moteur et les rôles |
| `categories` | salons : nom, type, sujet, accès, lecture seule, guide |
| `bot` | salons d'invitation, de journal, d'alerte et de webhooks |
| `textes` | messages du bot à personnaliser (facultatif) |
| `modules` | modules activés, salons cibles, réglages |

### 4.2 Fonctions du moteur

Dans le script v1.0, les commandes dépendent de clés de rôles fixes. Le kit sépare donc la
fonction du rôle : chaque alliance nomme ses rôles librement, puis les relie. **[PROPOSITION]**

| Fonction | Usage |
|---|---|
| `candidat` | attribué à l'arrivée ; accès au seul sas d'accueil |
| `invite` | diplomate externe ; accès au seul salon de diplomatie |
| `membre` | accès interne |
| `conseil`, `direction` | équipe de gestion (« staff ») |
| `specialites` | rôles choisis par les membres, sans aucun droit d'accès |
| `alerte` | seul rôle mentionné par `/alerte` |

Deux niveaux de droits en découlent : **interne** (`membre` et au-dessus) et **staff** (`conseil`
et `direction`).

### 4.3 Exemple neutre

```yaml
alliance:
  nom: "Alliance Exemple"
  tag: "EXM"
univers: "s999-xx"        # fictif
langue: "fr"
fuseau: "Europe/Paris"

roles:                    # du rang le plus bas au plus haut
  - {cle: nouveau, nom: "Nouveau", couleur: "#95A5A6"}
  - {cle: visiteur, nom: "Visiteur", couleur: "#95A5A6"}
  - {cle: joueur, nom: "Joueur", couleur: "#3498DB"}
  - {cle: attaque, nom: "Équipe attaque", couleur: "#C0392B"}
  - {cle: adjoint, nom: "Adjoint", couleur: "#E67E22"}
  - {cle: chef, nom: "Chef", couleur: "#F1C40F"}

fonctions:
  candidat: nouveau
  invite: visiteur
  membre: joueur
  conseil: adjoint
  direction: chef
  specialites: [attaque]
  alerte: attaque

categories:
  - nom: "Accueil"
    salons:
      - nom: "regles"
        type: texte
        sujet: "Règles du serveur"
        acces: [tous]
        lecture_seule: true
        guide: "Bienvenue. Utilisez votre pseudo de jeu."
  - nom: "Alliance"
    salons:
      - {nom: "annonces", type: texte, acces: [interne], lecture_seule: true}
      - {nom: "planning", type: texte, acces: [interne]}
      - {nom: "journal", type: texte, acces: [staff]}
      - {nom: "vocal", type: vocal, acces: [interne]}

bot:
  salon_invitation: "regles"
  salon_journal: "journal"
  salon_alerte: "planning"

modules:
  classement: {actif: true, salon: "annonces", heure: "08:00"}
  operations: {actif: true, salon: "planning"}
  ghosting: {actif: true}
```

Le schéma exact est fixé à l'implémentation. Un fichier d'exemple complet est livré avec le kit.

### 4.4 Validation

La configuration est validée en entier avant tout appel réseau. Chaque erreur cite le champ fautif
et la correction attendue. Sont refusés :

- une clé inconnue, un nom en double, un rôle ou un salon cible inexistant ;
- une fonction obligatoire non reliée à un rôle ;
- un guide qui dépasse 2 000 caractères avec son marqueur, limite d'un message Discord
  **[VÉRIFIÉ]** ;
- un token ou une URL de webhook dans le fichier. Un secret d'une autre forme, comme le « client
  secret », ne se reconnaît pas ; les messages d'erreur masquent donc toute longue valeur ;
- un rôle d'alerte, un salon d'invitation ou de webhook que ses destinataires ne verraient pas ou
  qui serait visible hors de l'alliance ;
- un module qui affiche des coordonnées dans un salon ouvert aux candidats, aux invités ou à tous
  **[PROPOSITION]**.

## 5. Modes d'exécution

| Mode | Effet |
|---|---|
| `--plan` | affiche hors ligne ce qui sera créé ; ni token ni réseau |
| installation | crée ou met à jour la structure, puis s'arrête |
| `--run` | installe, puis garde le bot en ligne |
| `--bot-only` | démarre le bot sans modifier la structure |
| `--webhooks` | crée les webhooks facultatifs et affiche leurs URL secrètes |
| `--icon` | applique une image locale au serveur |

La forme exacte de la ligne de commande peut changer, pas les comportements.

Technique : Python 3.12 et `discord.py>=2.6,<3`.

Fonctionnement en conteneur :

- aucune saisie au clavier : le serveur cible vient de `--guild-id` ou de `DISCORD_GUILD_ID` ;
- le token vient de la seule variable `DISCORD_BOT_TOKEN` ;
- l'installation se lance une fois, à la main ; le service permanent tourne en mode bot seul ;
- une tâche met à jour `/tmp/heartbeat` toutes les 30 s, pour le contrôle de santé ;
- SIGTERM ferme proprement la connexion ;
- l'état persistant va dans `/state`.

## 6. Garde-fous

Tous viennent du script v1.0 et sont obligatoires.

**Installation**

- Elle est explicite : saisie du mot `INSTALLER`, ou `--yes` avec un serveur cible désigné.
- Les contrôles (doublons, hiérarchie, permissions) précèdent toute écriture.
- Rien n'est supprimé : ni salon, ni rôle, ni message. Seuls les guides du bot sont modifiés.
- Un nom en double arrête l'installation ; l'utilisateur résout le conflit à la main.
- Les permissions des salons sont relues après écriture. Un écart arrête l'installation avant la
  publication des guides.
- Chaque guide porte un marqueur stable, `[<TAG>:guide:<salon>]`. Une relance le met à jour au
  lieu de le republier.
- Une installation interrompue se relance sans créer de doublon.

**Permissions**

- `@everyone` ne voit que les salons ouverts à tous, et perd les droits d'administration,
  d'invitation et de mention générale.
- Les rôles de spécialité n'ouvrent aucun accès.
- Dans un salon en lecture seule, seul le staff écrit.

**Bot en ligne**

- Aucune mention par défaut (`AllowedMentions.none()`).
- `/alerte` ne mentionne que le rôle relié à `alerte`, avec un délai de 60 s par membre.
- Le propriétaire, les administrateurs, le staff et tout rôle au-dessus du bot sont protégés des
  changements d'accréditation.
- Un changement d'accréditation conserve les rôles que le kit ne gère pas.
- Les invitations sont individuelles : 24 heures, un seul usage.
- Les arrivées, départs et accréditations sont écrits dans un salon de journal réservé au staff.

**Limites à documenter**

- Le propriétaire et les administrateurs Discord contournent toutes les permissions de salon.
- Le bot n'enregistre rien de ce qui se passe quand il est arrêté.

## 7. Commandes de base

| Commande | Droit | Effet |
|---|---|---|
| `/membre`, `/invite`, `/candidat` | staff | changer l'accréditation d'un joueur |
| `/invitation` | staff | créer une invitation individuelle |
| `/specialite` | interne | choisir ses spécialités |
| `/alerte` | interne | demander une défense groupée |

Les noms des trois premières sont une **[PROPOSITION]**.

## 8. API publique d'OGame

Adresse : `https://<univers>.ogame.gameforge.com/api/`. Aucune clé n'est requise.

| Fichier | Contenu | Mise à jour |
|---|---|---|
| `serverData.xml` | vitesses, dimensions, réglages de l'univers | 1 jour |
| `players.xml` | joueurs, statut, alliance | 1 jour |
| `alliances.xml` | alliances, tag, membres | 1 jour |
| `universe.xml` | planètes et lunes, avec coordonnées | 1 semaine |
| `highscore.xml?category=C&type=T` | classements | 1 heure |
| `playerData.xml?id=N` | fiche d'un joueur | 1 semaine |

**[VÉRIFIÉ]** Ces fichiers répondent sur un univers public, et le forum officiel confirme les
fréquences. `category` vaut 1 pour les joueurs et 2 pour les alliances. `type` vaut notamment
0 (total), 1 (économie), 2 (recherche) et 3 (militaire).

**[VÉRIFIÉ]** `?toJson=1` renvoie du JSON, testé sur `serverData.xml`. **[PROPOSITION]** Le kit lit
quand même le XML, format d'origine, avec la bibliothèque standard.

**[VÉRIFIÉ]** Le statut d'un joueur est une suite de lettres qui se combinent : `vi`, `Ib`, `vIb`.
Il faut tester chaque lettre, jamais l'égalité de la chaîne. Lettres observées :

| Lettre | Sens |
|---|---|
| `i` | inactif depuis 7 jours |
| `I` | inactif depuis 28 jours |
| `v` | mode vacances |
| `b` | banni |
| `a` | administrateur |
| `o` | hors-la-loi **[À VÉRIFIER]** |

Règles d'accès :

- lecture seule, avec un User-Agent générique ;
- cache dans `/state`, et au plus un téléchargement par fichier et par période ;
- une commande d'utilisateur lit le cache et ne déclenche jamais de téléchargement ;
- délai d'attente, requêtes espacées, reprise progressive après échec ;
- en cas d'erreur ou de réponse vide, garder l'ancien cache et afficher la date des données.

Le dernier point répond à un cas observé : une rafale d'une vingtaine de requêtes a fini en
erreur 503, puis en réponses vides. Aucune limite de débit n'est documentée.

`playerData.xml` demande une requête par joueur. **[PROPOSITION]** Composer les fiches à partir des
autres fichiers, déjà en cache, et s'en passer.

Les rapports de combat et d'espionnage exigent un agrément de Gameforge : ils sont hors périmètre.

## 9. Modules

Chaque module s'active séparément. Une réponse qui contient des coordonnées reste dans un salon
interne ou n'est visible que du demandeur (réponse éphémère).

### 9.1 Fiches

`/joueur <pseudo>`, `/alliance <tag>`, `/planetes <pseudo>` ; droit interne, autocomplétion sur le
cache.

- `/joueur` : rangs et points (total, économie, recherche, militaire), statut, alliance, nombre de
  planètes et de lunes.
- `/alliance` : nom, tag, membres, rang et points.
- `/planetes` : coordonnées `[G:S:P]` et lune éventuelle.
- Nom inconnu : proposer les plus proches. Cache absent : « données en cours de chargement ».

### 9.2 Inactifs

`/inactifs [galaxie] [systeme_min] [systeme_max] [rang_max]` ; droit interne, réponse éphémère ou
dans le salon configuré.

- Joueurs dont le statut contient `i` ou `I`, sans `v` ni `b`.
- Exclusion des alliances protégées, listées dans la configuration.
- Tri par points d'économie décroissants, avec les planètes de la plage demandée.
- Nombre de lignes plafonné, pagination par boutons.

### 9.3 Classement quotidien

- Publication une fois par jour, à l'heure et dans le salon configurés.
- Contenu : rang et points de l'alliance, écarts sur 24 heures et 7 jours, plus fortes progressions
  des membres, alliances juste au-dessus et juste en dessous.
- Historique quotidien dans `/state`. Un redémarrage ne provoque jamais de double publication.
- Sans historique suffisant, l'écart est signalé comme indisponible, pas comme nul.

### 9.4 Opérations

`/operation creer|liste|annuler` ; le staff crée et annule, les membres s'inscrivent.

- Champs : type (attaque groupée ou lune), cible, heure d'impact en **heure du serveur de jeu**,
  responsable, besoins.
- Boutons « Je participe », « Peut-être », « Retrait ». Ils fonctionnent encore après un
  redémarrage.
- Rappels 30 et 5 minutes avant l'impact, avec mention des seuls inscrits.

### 9.5 Calculateur de ghosting

`/ghost` aide à choisir une mission dont la flotte revient **après** le retour du joueur, pour
qu'elle ne soit jamais à quai pendant son absence.

**Entrées**

- origine et destination : coordonnées et type (planète, lune, champ de débris) ;
- vaisseaux et quantités ;
- niveaux des réacteurs, classe du joueur, bonus facultatifs (formes de vie, classe d'alliance) ;
- un pourcentage de vitesse, ou une heure de retour souhaitée (mode inverse).

**Sorties**

- durée de l'aller, heures d'arrivée et de retour, deutérium consommé ;
- en mode inverse : les couples destination et vitesse dont le retour suit de peu l'heure voulue,
  classés par consommation. Les destinations candidates viennent du joueur **[PROPOSITION]**.

**Distance**

| Cas | Distance |
|---|---|
| galaxies différentes | `20000 × Δg` |
| systèmes différents | `2700 + 95 × Δs` |
| positions différentes | `1000 + 5 × Δp` |
| même position | `5` |

Si l'univers est en anneau (`donutGalaxy`, `donutSystem`), `Δg` et `Δs` prennent le chemin le plus
court.

**Durée de l'aller**, en secondes, avec `pct` de 10 à 100 :

```
durée = round((35000 / pct × √(10 × distance / vitesse_min) + 10) / vitesse_univers)
```

Le pas de `pct` est de 10, ou de 5 pour la classe Général.

**Vitesse d'un vaisseau**

```
vitesse = base × (1 + bonus × niveau_réacteur) + bonus_de_classe + autres_bonus
```

Le bonus par niveau est de 10 % (combustion), 20 % (impulsion) ou 30 % (hyperespace). Changements
de réacteur à confirmer :

| Vaisseau | Impulsion | Hyperespace |
|---|---|---|
| petit transporteur | niveau 5 | |
| recycleur | niveau 17 | niveau 15 |
| bombardier | réacteur d'origine | niveau 8 |

Pour le petit transporteur et le recycleur, la consommation de base change aussi.

**Deutérium**, pour chaque type de vaisseau :

```
v     = 35000 / (durée × vitesse_univers − 10) × √(10 × distance / vitesse_vaisseau)
conso = conso_unitaire × nombre × distance / 35000 × (v / 10 + 1)²
total = round(somme des conso) + 1
```

**Retour** : deux fois la durée de l'aller, plus le temps passé sur place. Un rappel en vol ramène
la flotte en un temps égal au temps déjà écoulé.

**Statut des formules : [À VÉRIFIER].** Un recoupement avec un code tiers (SOURCES.md) confirme
les distances, la durée et les seuils de réacteurs. Il révèle aussi trois points absents du
cadrage initial :

1. le facteur de deutérium de l'univers (`globalDeuteriumSaveFactor`) s'applique à la
   consommation unitaire **avant arrondi**, pas au total ;
2. `fleetIgnoreEmptySystems` et `fleetIgnoreInactiveSystems` raccourcissent la distance entre
   systèmes. Si l'un est actif, le calcul doit en tenir compte ou prévenir que le résultat est
   faux ;
3. le temps passé sur place consomme du deutérium en plus.

Un code tiers n'est pas une preuve. Les cas relevés en jeu tranchent (§ 11).

**[VÉRIFIÉ]** `serverData.xml` fournit les réglages utiles : dimensions, anneaux, fuseau horaire,
bonus de classe et trois vitesses de flotte (`speedFleetPeaceful`, `speedFleetWar`,
`speedFleetHolding`). La vitesse à utiliser dépend de la mission.

**Exigences**

- Module séparé (`ghost.py`), fonctions pures, sans réseau ni dépendance à Discord.
- Table des vaisseaux avec sa source et sa date dans le code.
- Réponse **éphémère** : l'absence d'un joueur est une information sensible. Elle n'est ni
  journalisée ni conservée.
- Hypothèses affichées : heure du serveur, vitesse de l'univers, bonus pris en compte.
- Avertissement : « Calcul indicatif, vérifiez dans le jeu avant d'envoyer. »

## 10. Interdits

- Aucune connexion au jeu, aucune lecture automatisée de ses pages, aucune automatisation. TBot,
  ogamed, pyogame et ogame-bot-api sont exclus, y compris comme dépendances.
- Aucun secret dans le dépôt, les journaux ou les messages d'erreur. Seule exception : l'affichage
  des URL de webhooks, sur demande explicite (`--webhooks`).
- Aucune donnée personnelle hors de Discord. `/state` ne contient que les données publiques de
  l'API et l'état du bot, dont les identifiants Discord des inscrits aux opérations.
- Aucune permission Administrator pour un bot tiers. Voir le point ouvert n° 1.

## 11. Critères d'acceptation

1. `--plan` sur l'exemple neutre donne une sortie identique à la référence enregistrée dans les
   tests, sans réseau ni token.
2. La configuration d'une alliance réelle, dans son dépôt privé, redonne la structure du script
   v1.0. Cette comparaison ne se fait jamais ici.
3. Chaque refus du § 4.4 a un test.
4. Chaque garde-fou du § 6 a un test, avec un faux client Discord.
5. Le calculateur passe au moins dix cas de référence relevés en jeu ou dans un simulateur reconnu,
   avec leur source : chaque type de distance, anneau, pourcentages, consommation. Les coordonnées
   sont transposées.
6. Le cache et la lecture du XML sont testés sur des fichiers fictifs, y compris les statuts
   combinés, l'erreur 503 et la réponse vide.
7. L'installation réussit sur un serveur Discord de test. Une seconde exécution ne crée aucun
   doublon et ne supprime rien.
8. Une personne extérieure au projet suit la documentation de bout en bout avec l'exemple neutre.
9. Avant chaque publication, une recherche ne trouve ni secret ni donnée d'alliance réelle.

Le code s'écrit en développement piloté par les tests, en commençant par le calculateur et la
validation de la configuration.

## 12. Distribution

- Versions par tags Git (`v1.0.0`), selon SemVer. Un changement incompatible du format YAML impose
  une version majeure.
- Un `CHANGELOG.md` décrit chaque version et les migrations de configuration.
- Installation par `pip install git+https://…@vX.Y.Z`.
- Image Docker, pour une alliance sans VPS. Elle ne contient ni configuration ni secret.
- Fichier `LICENSE` (MIT) avant la première version.

## 13. Documentation GitHub Pages

Pages prévues **[PROPOSITION]** :

1. présentation et limites du kit ;
2. création de l'application Discord, permissions et intention « Server Members » ;
3. installation, avec pip puis avec Docker ;
4. référence de la configuration YAML, avec l'exemple neutre ;
5. modules et commandes ;
6. sécurité : token, webhooks, invitations, rotation d'un secret divulgué ;
7. mise à jour et dépannage.

Contraintes :

- Jekyll 3.10 en mode sûr, greffons de la liste blanche seulement ;
- publication par `git push`, sans workflow GitHub Actions ;
- textes en français, avec leurs accents.

## 14. Ordre de réalisation

1. Configuration YAML, validation et `--plan`.
2. Installation et bot, avec tous les garde-fous.
3. Calculateur de ghosting, d'abord comme module pur.
4. Cache de l'API, fiches, inactifs, classement.
5. Opérations AG/lune.
6. Documentation complète, puis version `v1.0.0`.

## 15. Serveur Discord de support

**[DÉCISION]** Le kit aura son propre serveur Discord, où ses utilisateurs demandent de l'aide. Il est
distinct du serveur de toute alliance.

**[PROPOSITION]** pour sa mise en place :

- le responsable du projet le crée et en reste propriétaire ; il ouvre avant la version `v1.0.0` ;
- salons : règles, annonces de versions, installation, configuration, idées ; les bogues vont dans
  les tickets GitHub, pour garder une trace publique ;
- les règles interdisent de publier un token, une URL de webhook ou un `.env`, et rappellent de
  révoquer tout secret divulgué ;
- le lien d'invitation, permanent, figure dans la documentation et le README. C'est une exception
  au § 6, qui vise les serveurs d'alliance ;
- aucun bot du kit n'y tourne au début : le kit est conçu pour une alliance, pas pour un support.

## 16. Points ouverts

1. **Permission Administrator.** Le script v1.0 l'exige pour installer, alors que le § 10 l'exclut
   pour un bot tiers, ce que le kit est pour ses utilisateurs. Recommandation : chercher une liste
   minimale de permissions ; à défaut, n'accorder Administrator que pendant l'installation. Contrainte
   **[VÉRIFIÉ]** : un bot ne peut donner à un rôle que les permissions qu'il possède. Il ne
   pourrait donc plus créer de rôle administrateur, ce qui semble souhaitable.
2. **Épinglage.** **[VÉRIFIÉ]** Depuis le 23 février 2026, Discord exige `PIN_MESSAGES` pour
   épingler ; `MANAGE_MESSAGES` ne suffit plus. La liste minimale doit l'inclure. Reste à décider si
   le conseil la reçoit aussi.
3. **Tests et image Docker.** Les règles du dépôt interdisent `.github/workflows/`. Recommandation :
   tout lancer à la main pour la première version. Une intégration continue sans déploiement de
   Pages demande un accord explicite. Le registre de l'image reste à choisir.
4. **Fichiers servis par Jekyll.** Tout fichier non exclu est publié sur le site. Ajouter le code,
   les tests, le Dockerfile et les fichiers de projet à `exclude:` dans `_config.yml` avant leur
   premier push.
5. **Droits à fixer à l'étape 2.** Ceux de `@everyone` sur le serveur (§ 6), ceux du bot dans les
   salons privés s'il n'a pas Administrator, et les droits vocaux que le script v1.0 ne règle pas
   (partage d'écran, messages et fichiers dans le salon vocal).
6. **Langues.** Les textes du bot sont d'abord en français. Faut-il prévoir l'anglais dès la
   première version ?
