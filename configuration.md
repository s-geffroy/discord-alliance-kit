---
layout: page
title: Configuration
permalink: /configuration/
---

Tout tient dans un fichier texte au format YAML. Le plus simple est de partir de
[l'exemple complet](https://github.com/s-geffroy/discord-alliance-kit/blob/main/exemples/alliance-exemple.yaml).
Le kit vérifie le fichier en entier et liste toutes les erreurs d'un coup.

Trois règles évitent la plupart des erreurs :

- l'alignement compte : utilisez des espaces, jamais de tabulation ;
- mettez les couleurs et les textes entre guillemets ;
- n'écrivez **jamais** de token ni d'adresse de webhook.

## Un fichier minimal

```yaml
alliance:
  nom: "Alliance Exemple"
  tag: "EXM"
univers: "s999-xx"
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
  alerte: attaque
  specialites: [attaque]

categories:
  - nom: "Accueil"
    salons:
      - nom: "regles"
        type: texte
        acces: [tous]
        lecture_seule: true
        guide: "Bienvenue. Utilisez votre pseudo de jeu."
  - nom: "Alliance"
    salons:
      - {nom: "discussion", type: texte, acces: [interne]}
      - {nom: "journal", type: texte, acces: [staff]}
      - {nom: "Salon vocal", type: vocal, acces: [interne]}

bot:
  salon_invitation: "regles"
  salon_journal: "journal"
  salon_alerte: "discussion"
```

## Rôles et fonctions

Nommez vos rôles comme vous voulez. La section `fonctions` dit au bot à quoi chacun sert :

| Fonction | Rôle de ce membre |
|---|---|
| `candidat` | donné à chaque arrivant |
| `invite` | diplomate d'une autre alliance |
| `membre` | joueur accepté |
| `conseil` | staff : modère, épingle, expulse |
| `direction` | staff : mêmes droits, et « Administrateur » si vous cochez la case |
| `alerte` | seul rôle mentionné par `/alerte` |
| `specialites` | rôles que les membres choisissent ; ils n'ouvrent aucun salon |

## Salons

| Réglage | Valeur |
|---|---|
| `type` | `texte` ou `vocal` |
| `acces` | un ou plusieurs de : `tous`, `candidat`, `invite`, `interne`, `staff` |
| `lecture_seule` | `true` : seul le staff écrit |
| `sujet` | texte affiché en haut du salon |
| `guide` | message que le bot publie et épingle |

`interne` désigne les membres et le staff. Dans un salon vocal, le kit règle qui voit, se connecte et
parle ; le partage d'écran et les messages suivent les réglages de votre serveur.

## Bot

- `salon_invitation` : salon où mènent les invitations ;
- `salon_journal` : arrivées, départs et changements de statut, pour le staff ;
- `salon_alerte` : salon où `/alerte` publie ;
- `salons_webhooks` (facultatif) : salons qui reçoivent un webhook avec `--webhooks`.

## Noms des commandes

La section `commandes` est facultative. Elle renomme les commandes dans Discord : 32 caractères au
plus, en minuscules, sans espace. Les clés sont `membre`, `invite`, `candidat`, `invitation`,
`specialite` et `alerte`.

```yaml
commandes:
  membre: "valider"
```

## Textes du bot

La section `textes` est facultative elle aussi :

| Clé | Moment |
|---|---|
| `alerte_titre` | titre du message d'alerte |
| `alerte_envoyee` | réponse à l'auteur de l'alerte |
| `bot_en_ligne` | message du journal au démarrage |
| `refus_acces` | réponse à un membre qui n'a pas le droit |
| `hors_service` | réponse pendant le démarrage du bot |
| `specialite_aucune` | choix « Aucune » de `/specialite` |
| `specialite_toutes` | choix « Toutes » de `/specialite` |

## Modules

Les modules OGame (`fiches`, `inactifs`, `classement`, `operations`, `ghosting`) sont acceptés dans le
fichier, mais ils ne font encore rien. Le kit vous le rappelle à chaque lancement.
