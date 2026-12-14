"""Droits calculés, sous les noms de permissions de discord.py. Ni réseau, ni Discord.

Un droit absent d'un dictionnaire n'est pas réglé : Discord applique alors les
droits globaux du rôle.
"""

from dataclasses import dataclass

from .configuration import TOUS, Categorie, Configuration, Salon

_JAMAIS = {"create_instant_invite": False, "mention_everyone": False}


_CONSEIL = frozenset({"manage_messages", "pin_messages", "kick_members"})

# Retirés au rôle de tous les membres ; ses autres droits sont conservés.
DROITS_RETIRES_A_TOUS = (
    "administrator", "manage_channels", "manage_roles", "manage_guild", "manage_webhooks",
    "manage_messages", "kick_members", "ban_members", "manage_threads", "moderate_members",
    "create_instant_invite", "mention_everyone",
)

# Noms des permissions dans l'interface française de Discord.
NOMS_DISCORD = {
    "administrator": "Administrateur",
    "ban_members": "Bannir des membres",
    "manage_nicknames": "Gérer les pseudos",
    "manage_threads": "Gérer les fils",
    "moderate_members": "Exclure temporairement des membres",
    "add_reactions": "Ajouter des réactions",
    "attach_files": "Joindre des fichiers",
    "connect": "Se connecter",
    "create_instant_invite": "Créer une invitation",
    "create_private_threads": "Créer des fils privés",
    "create_public_threads": "Créer des fils publics",
    "embed_links": "Intégrer des liens",
    "kick_members": "Expulser des membres",
    "manage_channels": "Gérer les salons",
    "manage_guild": "Gérer le serveur",
    "manage_messages": "Gérer les messages",
    "manage_roles": "Gérer les rôles",
    "manage_webhooks": "Gérer les webhooks",
    "mention_everyone": "Mentionner @everyone, @here et tous les rôles",
    "pin_messages": "Épingler des messages",
    "read_message_history": "Voir les anciens messages",
    "send_messages": "Envoyer des messages",
    "send_messages_in_threads": "Envoyer des messages dans les fils",
    "speak": "Parler",
    "use_application_commands": "Utiliser les commandes de l'application",
    "use_voice_activation": "Utiliser la détection de la voix",
    "view_channel": "Voir les salons",
}


@dataclass(frozen=True)
class DroitsBot:
    permanent: frozenset[str]
    installation: frozenset[str]


def droits_bot(config: Configuration, webhooks: bool = False) -> DroitsBot:
    """Droits à donner au bot sur le serveur. Administrator n'en fait pas partie."""
    permanent = frozenset({"view_channel", "send_messages", "read_message_history", "embed_links",
                           "manage_roles", "create_instant_invite"})
    # Discord ne laisse un bot régler que les droits qu'il possède.
    regles = set(permanent) | {"manage_guild", "manage_channels"}
    for categorie in config.categories:
        groupes = [*droits_categorie(config, categorie).values(), acces_bot_categorie(categorie)]
        for salon in categorie.salons:
            groupes += [*droits_salon(config, salon).values(), acces_bot_salon(config, salon)]
        regles.update(droit for droits in groupes for droit in droits)
    for role in config.roles:
        regles |= droits_role(config, role.cle, False)
    if webhooks:
        regles.add("manage_webhooks")
    return DroitsBot(permanent, frozenset(regles))


def acces_bot_salon(config: Configuration, salon: Salon) -> dict[str, bool]:
    """Accès du rôle du bot : le refus posé sur @everyone s'applique aussi à lui."""
    if salon.vocal:
        # Sans « Se connecter », Discord empêche aussi de gérer le salon.
        return {"view_channel": True, "connect": True}
    acces = {"view_channel": True, "send_messages": True, "read_message_history": True, "embed_links": True}
    if salon.nom == config.bot.salon_invitation:
        acces["create_instant_invite"] = True
    if salon.nom == config.bot.salon_alerte:
        acces["mention_everyone"] = True  # nécessaire pour mentionner un rôle non mentionnable
    return acces


def acces_bot_categorie(categorie: Categorie) -> dict[str, bool]:
    return {"view_channel": True} | ({"connect": True} if _vocale(categorie) else {})


def droits_role(config: Configuration, cle: str, bot_administrateur: bool) -> frozenset[str]:
    """Droits globaux d'un rôle du kit. Pour @everyone, voir DROITS_RETIRES_A_TOUS."""
    if cle not in {r.cle for r in config.roles}:
        raise ValueError(f"{cle} n'est pas un rôle de la configuration")
    if cle == config.fonctions.direction:
        # Un bot ne peut pas donner Administrator s'il ne l'a pas : le propriétaire le coche.
        return frozenset({"administrator"}) if bot_administrateur else _CONSEIL
    return _CONSEIL if cle == config.fonctions.conseil else frozenset()


def droits_salon(config: Configuration, salon: Salon) -> dict[str, dict[str, bool]]:
    return _droits(config, salon.roles_acces, salon.lecture_seule, salon.vocal)


def droits_categorie(config: Configuration, categorie: Categorie) -> dict[str, dict[str, bool]]:
    """Un salon ajouté à la main dans la catégorie reste ainsi réservé au staff."""
    return _droits(config, config.fonctions.staff, False, _vocale(categorie))


def _vocale(categorie):
    return bool(categorie.salons) and all(s.vocal for s in categorie.salons)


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
