"""Connexion à Discord, arrêt propre et signe de vie."""

import asyncio
import logging
import math
import signal
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

import discord

from .bot import Relais, controler_droits
from .configuration import Configuration
from .installation import ErreurInstallation, Options, controler, installer, lire_structure

PERIODE_BATTEMENT = 30  # secondes
_journal = logging.getLogger(__name__)


class ErreurExecution(Exception):
    """Arrêt anormal, avec une phrase pour l'utilisateur."""


@dataclass(frozen=True)
class Mode:
    installation: bool
    permanent: bool


async def executer(config: Configuration, mode: Mode, serveur_id: int, token: str, *,
                   options: Options = Options(), demander: Callable[[str], Awaitable[str]] | None = None,
                   battement: Path | None = None, afficher: Callable[[str], None] = print) -> None:
    """`demander` pose une question dans le terminal ; None installe sans confirmation ni pause."""
    client = Relais(config, serveur_id, permanent=mode.permanent)
    arret = asyncio.Event()
    for numero in (signal.SIGTERM, signal.SIGINT):
        try:
            asyncio.get_running_loop().add_signal_handler(numero, arret.set)
        except NotImplementedError:  # Windows : Ctrl+C lève KeyboardInterrupt
            pass
    connexion = asyncio.create_task(client.start(token))
    debut_ecriture = asyncio.Event()
    travail = asyncio.create_task(
        _travailler(client, config, mode, options, demander, afficher, debut_ecriture))
    demande = asyncio.create_task(arret.wait())
    taches = [travail, demande, connexion]
    if battement:
        taches.append(asyncio.create_task(_battre(client, battement)))
    try:
        await asyncio.wait(taches, return_when=asyncio.FIRST_COMPLETED)
        finies = [t for t in taches if t.done()]
    finally:
        # `close` ne réveille pas une attente de reconnexion : il faut aussi annuler.
        for tache in (travail, demande, *taches[3:]):
            tache.cancel()
        await client.close()
        connexion.cancel()
        await asyncio.gather(*taches, return_exceptions=True)
    if travail in finies:
        _rendre(travail)
    elif demande in finies:
        if mode.installation and not client.en_service:
            if not debut_ecriture.is_set():
                raise ErreurExecution("Arrêt demandé : rien n'a été modifié.")
            raise ErreurExecution("Arrêt demandé avant la fin. Ce qui est déjà créé est conservé : relancez "
                                  "pour continuer.")
    else:
        _rendre(next(t for t in finies if t is not demande), connexion=connexion)


def _rendre(tache, connexion=None):
    """Transmet l'erreur d'une tâche finie, traduite si elle vient de Discord."""
    erreur = tache.exception()
    if erreur is None and tache is not connexion:
        return
    if isinstance(erreur, (ErreurExecution, ErreurInstallation)):
        raise erreur
    if isinstance(erreur, discord.LoginFailure):
        texte = "Token refusé par Discord. Créez-en un nouveau dans Developer Portal > Bot > Reset Token."
    elif isinstance(erreur, discord.PrivilegedIntentsRequired):
        texte = "Activez « Server Members Intent » dans Developer Portal > Bot, puis relancez."
    elif tache is connexion:
        # discord.py peut finir ici sur une erreur interne si la première connexion échoue.
        texte = f"Connexion à Discord impossible ou perdue ({type(erreur).__name__}). Réessayez plus tard."
    elif isinstance(erreur, discord.HTTPException):
        texte = (f"Discord a refusé une opération (HTTP {erreur.status}, code {erreur.code} : {erreur.text}). "
                 "Ce qui est déjà créé est conservé. Corrigez la cause, puis relancez.")
    else:
        _journal.debug("Erreur imprévue", exc_info=erreur)
        texte = f"Erreur imprévue ({type(erreur).__name__}). Ce qui est déjà créé est conservé."
    raise ErreurExecution(texte) from None


async def _travailler(client, config, mode, options, demander, afficher, debut_ecriture):
    await client.pret.wait()
    serveur = client.get_guild(client.serveur_id)
    if serveur is None:
        raise ErreurExecution("Serveur introuvable. Vérifiez l'identifiant, et invitez le bot avec l'adresse "
                              "donnée par --lien-bot.")
    if serveur.unavailable:
        raise ErreurExecution("Le serveur est momentanément indisponible chez Discord. Réessayez plus tard.")
    if mode.installation:
        controle = await controler(serveur, config, options)
        afficher(f"Serveur cible : {serveur.name} ({serveur.id})")
        afficher(f"Il sera nommé « {config.nom_serveur} ». Les rôles, salons et accès de la configuration seront "
                 "créés ou mis à jour. Le reste est conservé.")
        for avertissement in controle.avertissements:
            afficher(f"Attention : {avertissement}")
        if demander and await demander("Tapez INSTALLER pour continuer : ") != "INSTALLER":
            afficher("Installation annulée : rien n'a été modifié.")
            return
        debut_ecriture.set()

        async def pause():
            f, noms = config.fonctions, {r.cle: r.nom for r in config.roles}
            afficher("\nLes rôles existent. Donnez-les maintenant à vos membres, dans Discord : clic droit sur un "
                     "membre > Rôles.\n"
                     f"  Membres : « {noms[f.membre]} »   Invités : « {noms[f.invite]} »\n"
                     f"  Staff : « {noms[f.conseil]} », « {noms[f.direction]} »\n"
                     "Les salons seront réglés ensuite. Un membre laissé sans rôle deviendra candidat au démarrage "
                     "du bot.")
            await demander("Quand c'est fait, appuyez sur Entrée : ")
        structure = await installer(controle, afficher, pause if demander else None)
    else:
        structure = await lire_structure(serveur, config)
        for avertissement in controler_droits(structure, config):
            afficher(f"Attention : {avertissement}")
    if mode.permanent:
        await client.mettre_en_service(structure)
        afficher("Bot en ligne. Ctrl+C pour l'arrêter.")
        await client.retire.wait()
        raise ErreurExecution("Le bot a été retiré du serveur.")


async def _battre(client, fichier):
    """Touche le fichier tant que Discord répond ; un superviseur peut en lire la date."""
    await client.pret.wait()
    while True:
        if client.is_ready() and math.isfinite(client.latency):
            try:
                fichier.touch()
            except OSError:
                raise ErreurExecution(f"--battement : impossible d'écrire {fichier}.") from None
        await asyncio.sleep(PERIODE_BATTEMENT)
