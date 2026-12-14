---
layout: page
title: Installation
permalink: /installation/
---

Comptez une demi-heure. Essayez d'abord sur un **serveur Discord de test**, vide : vous verrez le
résultat sans rien risquer sur celui de votre alliance.

## Ce qu'il vous faut

- [Python 3.12 ou plus](https://www.python.org/downloads/) et [Git](https://git-scm.com/downloads) ;
- un serveur Discord dont vous êtes propriétaire ;
- une machine allumée en permanence, si vous voulez garder le bot en ligne.

## 1. Installer le kit

Dans un terminal, créez un dossier de travail et un environnement Python pour le kit.

Sous Linux et macOS :

```bash
python3 -m venv kit
source kit/bin/activate
pip install git+https://github.com/s-geffroy/discord-alliance-kit@v0.2.0rc2
```

Sous Windows, dans PowerShell :

```text
py -m venv kit
kit\Scripts\Activate.ps1
pip install git+https://github.com/s-geffroy/discord-alliance-kit@v0.2.0rc2
```

Dans un nouveau terminal, relancez la ligne « activate » avant d'utiliser le kit.

## 2. Décrire votre alliance

Copiez
[l'exemple fictif](https://github.com/s-geffroy/discord-alliance-kit/blob/main/exemples/alliance-exemple.yaml)
dans un fichier `mon-alliance.yaml`, puis adaptez-le avec la page
[Configuration]({{ '/configuration/' | relative_url }}). Affichez le résultat, sans rien créer :

```bash
discord-alliance-kit --config mon-alliance.yaml --plan
```

## 3. Créer le bot dans Discord

1. Ouvrez le [portail des développeurs](https://discord.com/developers/applications), puis
   **New Application**.
2. Dans **General Information**, copiez l'**Application ID**.
3. Dans **Bot**, activez **Server Members Intent** et enregistrez. Sans elle, le bot ne voit pas les
   arrivées.
4. Dans **Installation**, choisissez **None** pour le lien d'installation, puis désactivez **Public Bot**
   dans **Bot**. Vous serez ainsi la seule personne à pouvoir inviter ce bot.
5. Dans **Bot**, cliquez sur **Reset Token**. Enregistrez le token, seul, dans un fichier `token.txt` de
   votre dossier de travail, hors de tout dépôt Git et de tout dossier partagé. Sous Linux et macOS,
   protégez-le avec `chmod 600 token.txt`. Ce token donne le contrôle du bot : voyez la page
   [Sécurité]({{ '/securite/' | relative_url }}).

## 4. Inviter le bot

Affichez l'adresse d'invitation, qui contient la liste exacte des permissions :

```bash
discord-alliance-kit --config mon-alliance.yaml --lien-bot APPLICATION_ID
```

Ouvrez-la, choisissez votre serveur et validez sans décocher de permission. Le kit ne demande pas la
permission « Administrateur ».

## 5. Installer la structure

Dans Discord, activez le mode développeur (**Paramètres utilisateur > Avancés**). Faites un clic droit
sur votre serveur, puis **Copier l'identifiant du serveur**.

Indiquez ensuite où se trouve le token. Sous Linux et macOS :

```bash
export DISCORD_BOT_TOKEN_FILE=token.txt
```

Sous Windows, dans PowerShell :

```text
$env:DISCORD_BOT_TOKEN_FILE = "token.txt"
```

Lancez l'installation :

```bash
discord-alliance-kit --config mon-alliance.yaml --guild-id IDENTIFIANT_DU_SERVEUR --installer
```

Le kit contrôle le serveur, affiche ce qu'il faut savoir, puis attend que vous tapiez `INSTALLER`.
Avant cela, il n'a rien modifié.

À la fin, il affiche une invitation valable 24 heures pour une personne.

### Si votre serveur sert déjà

Lisez les lignes « Attention » avant de taper `INSTALLER`.

- **Un rôle qui porte le même nom qu'un rôle du fichier est repris**, avec ses porteurs. Ses droits sont
  remplacés. Vérifiez qui porte déjà un rôle du staff.
- **Chaque membre sans rôle de l'alliance devient candidat** au premier démarrage du bot. Donnez leur rôle
  à vos membres actuels pendant l'installation, comme ci-dessous.

### Donner les rôles à vos membres

Le kit crée d'abord les rôles, puis **fait une pause** avant de toucher aux salons. Vos membres gardent
donc leurs accès pendant ce temps.

1. Dans Discord, faites un clic droit sur un membre, puis **Rôles**, et cochez le sien. N'oubliez pas
   votre propre rôle.
2. Quand c'est fait, revenez au terminal et appuyez sur Entrée. L'installation continue.

Avec `--yes`, il n'y a pas de pause : donnez les rôles après `--installer`, puis lancez `--bot-only`.

### Si l'installation s'interrompt

**Rien n'est supprimé.** Les rôles, salons et messages étrangers au kit restent en place. Relancez
la même commande : elle reprend sans créer de doublon.

## 6. Garder le bot en ligne

```bash
discord-alliance-kit --config mon-alliance.yaml --guild-id IDENTIFIANT_DU_SERVEUR --bot-only
```

Le bot répond aux commandes, donne le rôle de candidat aux arrivants et tient le journal, tant que
cette commande tourne. Il rattrape au démarrage les arrivées qu'il a manquées.

Pour un service permanent, préférez `--bot-only` à `--run`, qui réinstalle à chaque démarrage.

| Commande | Qui | Effet |
|---|---|---|
| `/membre`, `/invite`, `/candidat` | staff | changer le statut d'un joueur |
| `/invitation` | staff | créer une invitation, 24 heures, une personne |
| `/specialite` | membres et staff | choisir sa spécialité |
| `/alerte` | membres et staff | demander une défense groupée, une fois par minute |

Changer le statut d'un joueur lui retire ses spécialités ; ses autres rôles sont conservés.

## Toutes les options

| Option | Effet |
|---|---|
| `--plan` | afficher le plan, hors ligne |
| `--lien-bot ID` | afficher l'adresse qui invite le bot |
| `--installer` | installer ou mettre à jour, puis quitter |
| `--run` | installer, puis rester en ligne |
| `--bot-only` | rester en ligne, sans installer |
| `--config FICHIER` | votre configuration |
| `--guild-id ID` | serveur cible, ou variable `DISCORD_GUILD_ID` |
| `--yes` | installer sans confirmation ni pause ; obligatoire sans terminal |
| `--icon IMAGE` | changer l'icône du serveur (PNG ou JPEG) |
| `--webhooks` | avec `--installer` : créer les webhooks prévus et afficher leurs adresses secrètes ; avec `--lien-bot` : demander la permission nécessaire |
| `--battement FICHIER` | toucher ce fichier toutes les 30 secondes tant que Discord répond |

Codes de sortie : `0` réussite, `1` échec sur Discord, `2` configuration ou commande refusée.

## Modifier votre serveur plus tard

Changez le fichier, vérifiez-le avec `--plan`, puis relancez `--installer`. À savoir :

- renommer un rôle ou un salon dans le fichier en crée un **nouveau** ; l'ancien reste. Renommez-le
  d'abord dans Discord, à l'identique, puis dans le fichier ;
- les accès des salons du kit reviennent à ceux du fichier. Le kit vous prévient avant de le faire ;
- après chaque installation, **redémarrez le bot permanent** pour qu'il relise le serveur.

## En cas de problème

**« Le bot ne peut pas gérer le rôle… »** Dans **Paramètres du serveur > Rôles**, faites glisser le rôle
du bot au-dessus des rôles cités.

**« Il manque des permissions… »** Cochez-les pour le rôle du bot, ou réinvitez-le avec `--lien-bot`.

**« … invisible(s) pour le bot »** Le kit refuse d'installer s'il ne voit pas tout : il pourrait créer un
doublon. Donnez au rôle du bot « Voir le salon » sur vos salons privés, le temps de l'installation.

**« … existe en double »** Deux éléments portent le même nom. Renommez celui qui est en trop.

**Les commandes n'apparaissent pas.** Vérifiez que le bot est en ligne, puis redémarrez Discord.

**Discord refuse tout alors que les permissions sont bonnes.** Si votre serveur exige la double
authentification pour la modération, activez-la sur le compte qui possède l'application.
