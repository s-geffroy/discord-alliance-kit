"""Droits calculés, sous les noms de permissions de discord.py. Ni réseau, ni Discord.

Un droit absent d'un dictionnaire n'est pas réglé : Discord applique alors les
droits globaux du rôle.
"""

from .configuration import TOUS, Categorie, Configuration, Salon

_JAMAIS = {"create_instant_invite": False, "mention_everyone": False}


def droits_role(config: Configuration, cle: str) -> frozenset[str]:
    """Droits globaux d'un rôle du kit. Ceux de @everyone se règlent à l'installation."""
    if cle not in {r.cle for r in config.roles}:
        raise ValueError(f"{cle} n'est pas un rôle de la configuration")
    if cle == config.fonctions.direction:
        return frozenset({"administrator"})
    if cle == config.fonctions.conseil:
        return frozenset({"manage_messages", "kick_members"})
    return frozenset()


def droits_salon(config: Configuration, salon: Salon) -> dict[str, dict[str, bool]]:
    return _droits(config, salon.roles_acces, salon.lecture_seule, salon.vocal)


def droits_categorie(config: Configuration, categorie: Categorie) -> dict[str, dict[str, bool]]:
    """Un salon ajouté à la main dans la catégorie reste ainsi réservé au staff."""
    vocale = bool(categorie.salons) and all(s.vocal for s in categorie.salons)
    return _droits(config, config.fonctions.staff, False, vocale)


def _droits(config, acces, lecture_seule, vocal):
    staff = config.fonctions.staff
    droits = {TOUS: {"view_channel": False, **_JAMAIS}}
    for cle in acces:
        if vocal:
            droits[cle] = {"view_channel": True, "connect": True, "speak": True,
                           "use_voice_activation": True, **_JAMAIS}
        else:
            ecrire = not lecture_seule or cle in staff
            # Ouvert à tous, un salon l'est aussi aux candidats et aux arrivants sans rôle.
            droits[cle] = _droits_texte(
                ecrire, joindre=ecrire and cle not in (TOUS, config.fonctions.candidat))
    if TOUS in acces:
        # Même dans un salon public en lecture seule, le staff peut écrire.
        for cle in staff:
            droits[cle] = {"view_channel": True, "send_messages": True, "read_message_history": True,
                           "attach_files": True, "embed_links": True,
                           "use_application_commands": True, **_JAMAIS}
    return droits


def _droits_texte(ecrire, joindre):
    return {
        "view_channel": True, "read_message_history": True,
        "send_messages": ecrire, "attach_files": joindre, "embed_links": ecrire,
        "add_reactions": ecrire, "use_application_commands": ecrire,
        "create_public_threads": False, "create_private_threads": False,
        "send_messages_in_threads": False, **_JAMAIS,
    }
