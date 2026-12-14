"""Ligne de commande. Le réseau et discord.py ne sont chargés que par les modes qui s'en servent."""

import argparse
import os
import re
import sys
import threading
from pathlib import Path

from . import __version__
from .configuration import ErreurConfiguration, charger
from .environnement import ErreurEnvironnement, lire_serveur, lire_token
from .plan import rendre_plan


def main(argv: list[str] | None = None) -> int:
    for flux in (sys.stdout, sys.stderr):
        # Une console Windows ancienne ne sait pas afficher tous les caractères.
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(errors="replace")
    args = _lire_arguments(argv)
    try:
        config = charger(args.config)
    except ErreurConfiguration as exc:
        print("Configuration refusée :", *(f"  - {e}" for e in exc.erreurs), sep="\n", file=sys.stderr)
        return 2
    if args.lien_bot:
        print(_lien_bot(config, args.lien_bot, args.webhooks))
        return 0
    if args.plan:
        print(rendre_plan(config), end="")
    actifs = [nom for nom, module in config.modules.items() if module["actif"]]
    if actifs:
        print(f"Modules pas encore disponibles : {', '.join(actifs)}.", file=sys.stderr)
    return 0 if args.plan else _se_connecter(config, args)


def _lire_arguments(argv):
    analyseur = argparse.ArgumentParser(
        prog="discord-alliance-kit",
        description="Installe et anime le serveur Discord d'une alliance OGame.",
        epilog="Le token du bot se lit dans DISCORD_BOT_TOKEN_FILE (chemin d'un fichier) ou DISCORD_BOT_TOKEN.")
    analyseur.add_argument("--version", action="version", version=__version__)
    analyseur.add_argument("--config", type=Path, required=True, metavar="FICHIER",
                           help="configuration YAML de l'alliance")
    modes = analyseur.add_mutually_exclusive_group(required=True)
    modes.add_argument("--plan", action="store_true", help="afficher hors ligne ce qui sera créé")
    modes.add_argument("--lien-bot", metavar="IDENTIFIANT",
                       help="afficher l'adresse qui invite le bot ; IDENTIFIANT est celui de l'application Discord")
    modes.add_argument("--installer", action="store_true", help="créer ou mettre à jour le serveur, puis quitter")
    modes.add_argument("--run", action="store_true", help="installer, puis rester en ligne")
    modes.add_argument("--bot-only", action="store_true", help="rester en ligne, sans installer")
    analyseur.add_argument("--guild-id", metavar="IDENTIFIANT", help="serveur cible (ou DISCORD_GUILD_ID)")
    analyseur.add_argument("--yes", action="store_true", help="installer sans demander de confirmation")
    analyseur.add_argument("--webhooks", action="store_true",
                           help="créer les webhooks prévus et afficher leurs adresses secrètes")
    analyseur.add_argument("--icon", type=Path, metavar="IMAGE", help="icône du serveur, en PNG ou JPEG")
    analyseur.add_argument("--battement", type=Path, metavar="FICHIER",
                           help="fichier touché toutes les 30 secondes tant que Discord répond")
    args = analyseur.parse_args(argv)
    installe = args.installer or args.run
    if (args.yes or args.icon) and not installe:
        analyseur.error("--yes et --icon vont avec --installer ou --run")
    if args.webhooks and not (args.installer or args.lien_bot):
        # Pas avec --run : un service réafficherait les adresses secrètes à chaque démarrage.
        analyseur.error("--webhooks va avec --installer ou --lien-bot")
    if args.battement and not (args.run or args.bot_only):
        analyseur.error("--battement va avec --run ou --bot-only")
    if args.lien_bot is not None and not re.fullmatch(r"[0-9]{17,20}", args.lien_bot):
        analyseur.error("--lien-bot attend l'« Application ID » du Developer Portal : 17 à 20 chiffres")
    return args


def _lien_bot(config, application, webhooks):
    import discord

    from .permissions import droits_bot
    droits = discord.Permissions(**dict.fromkeys(droits_bot(config, webhooks).installation, True))
    return discord.utils.oauth_url(application, permissions=droits, scopes=("bot", "applications.commands"))


def _se_connecter(config, args):
    try:
        serveur, token = lire_serveur(args.guild_id, os.environ), lire_token(os.environ)
        icone = _lire_icone(args.icon)
        if (args.installer or args.run) and not args.yes and not _est_un_terminal():
            raise ErreurEnvironnement("Sans terminal, la confirmation est impossible : ajoutez --yes.")
    except ErreurEnvironnement as exc:
        print(exc, file=sys.stderr)
        return 2

    import asyncio

    import discord

    from .execution import ErreurExecution, Mode, executer
    from .installation import ErreurInstallation, Options
    discord.utils.setup_logging()

    async def confirmer():
        return args.yes or await _demander("Tapez INSTALLER pour continuer : ") == "INSTALLER"
    try:
        asyncio.run(executer(
            config, Mode(installation=args.installer or args.run, permanent=args.run or args.bot_only),
            serveur, token, options=Options(webhooks=args.webhooks, icone=icone), confirmer=confirmer,
            battement=args.battement))
    except (ErreurExecution, ErreurInstallation) as exc:
        print(f"ÉCHEC : {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0 if args.bot_only else 1
    return 0


def _est_un_terminal():
    return sys.stdin is not None and sys.stdin.isatty()


async def _demander(invite):
    import asyncio

    boucle, reponse = asyncio.get_running_loop(), asyncio.Future()

    def rendre(texte):
        if not reponse.done():
            reponse.set_result(texte)

    def lire():
        try:
            texte = input(invite).strip()
        except EOFError:
            texte = ""
        try:
            boucle.call_soon_threadsafe(rendre, texte)
        except RuntimeError:  # programme déjà arrêté
            pass
    try:
        # Sans fil d'exécution : bloqué dans `input`, il empêcherait le programme de s'arrêter.
        boucle.add_reader(sys.stdin, lambda: rendre(sys.stdin.readline().strip()))
    except NotImplementedError:  # Windows
        threading.Thread(target=lire, daemon=True).start()
        return await reponse
    print(invite, end="", flush=True)
    try:
        return await reponse
    finally:
        boucle.remove_reader(sys.stdin)


def _lire_icone(chemin):
    if chemin is None:
        return None
    try:
        image = chemin.read_bytes()
    except OSError:
        raise ErreurEnvironnement(f"--icon : {chemin} est absent ou illisible.") from None
    if not image.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        raise ErreurEnvironnement("--icon : l'image doit être au format PNG ou JPEG.")
    return image
