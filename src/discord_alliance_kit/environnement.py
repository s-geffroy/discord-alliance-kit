"""Ce qui ne va jamais dans la configuration : le token et le serveur cible."""

import re
from collections.abc import Mapping
from pathlib import Path


class ErreurEnvironnement(Exception):
    """Réglage absent ou refusé. Le message ne contient jamais le token."""


def lire_token(env: Mapping[str, str]) -> str:
    direct, fichier = env.get("DISCORD_BOT_TOKEN"), env.get("DISCORD_BOT_TOKEN_FILE")
    if direct and fichier:
        raise ErreurEnvironnement(
            "DISCORD_BOT_TOKEN et DISCORD_BOT_TOKEN_FILE sont définies : gardez une seule des deux.")
    if not direct and not fichier:
        raise ErreurEnvironnement(
            "Token absent. Définissez DISCORD_BOT_TOKEN_FILE (chemin d'un fichier) ou DISCORD_BOT_TOKEN.")
    if fichier:
        try:
            direct = Path(fichier).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            raise ErreurEnvironnement(
                "Le fichier indiqué par DISCORD_BOT_TOKEN_FILE est absent ou illisible.") from None
    token = direct.strip()
    if not token:
        raise ErreurEnvironnement("Le token est vide.")
    if re.search(r"\s", token):
        raise ErreurEnvironnement("Le token contient un espace ou plusieurs lignes : ne gardez que le token.")
    if not token.isascii() or not token.isprintable():
        raise ErreurEnvironnement("Le token contient un caractère imprévu : copiez-le de nouveau depuis Discord.")
    return token


def lire_serveur(option: str | None, env: Mapping[str, str]) -> int:
    option, variable = (option or "").strip(), env.get("DISCORD_GUILD_ID", "").strip()
    if option and variable and option != variable:
        raise ErreurEnvironnement("--guild-id et DISCORD_GUILD_ID désignent deux serveurs différents.")
    identifiant = option or variable
    if not identifiant:
        raise ErreurEnvironnement("Serveur cible absent. Ajoutez --guild-id ou DISCORD_GUILD_ID.")
    if not re.fullmatch(r"[0-9]{17,20}", identifiant):
        raise ErreurEnvironnement(
            "L'identifiant du serveur compte 17 à 20 chiffres. "
            "Dans Discord : mode développeur, clic droit sur le serveur, « Copier l'identifiant ».")
    return int(identifiant)
