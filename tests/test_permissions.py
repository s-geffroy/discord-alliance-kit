"""Table des droits écrite à la main, sur l'exemple neutre."""
import dataclasses

import pytest

from conftest import EXEMPLE
from discord_alliance_kit.configuration import charger
from discord_alliance_kit.permissions import (
    DROITS_RETIRES_A_TOUS, NOMS_DISCORD, acces_bot_categorie, acces_bot_salon, droits_bot,
    droits_categorie, droits_role, droits_salon)

CONFIG = charger(EXEMPLE)
SALONS = {s.nom: s for c in CONFIG.categories for s in c.salons}
CATEGORIES = {c.nom: c for c in CONFIG.categories}

FERME = {"view_channel": False, "create_instant_invite": False, "mention_everyone": False}
LECTURE = {
    "view_channel": True, "read_message_history": True, "send_messages": False, "attach_files": False,
    "embed_links": False, "add_reactions": False, "create_public_threads": False,
    "create_private_threads": False, "send_messages_in_threads": False, "use_application_commands": False,
    "create_instant_invite": False, "mention_everyone": False,
}
ECRITURE = LECTURE | dict.fromkeys(
    ("send_messages", "attach_files", "embed_links", "add_reactions", "use_application_commands"), True)
STAFF_SALON_PUBLIC = {
    "view_channel": True, "send_messages": True, "read_message_history": True, "attach_files": True,
    "embed_links": True, "use_application_commands": True, "create_instant_invite": False,
    "mention_everyone": False,
}
VOCAL = {
    "view_channel": True, "connect": True, "speak": True, "use_voice_activation": True,
    "create_instant_invite": False, "mention_everyone": False,
}

ATTENDUS = {
    "regles": {"everyone": LECTURE, "adjoint": STAFF_SALON_PUBLIC, "chef": STAFF_SALON_PUBLIC},
    "candidatures": {"everyone": FERME, "nouveau": ECRITURE | {"attach_files": False},
                     "adjoint": ECRITURE, "chef": ECRITURE},
    "diplomatie": {"everyone": FERME, "visiteur": ECRITURE, "adjoint": ECRITURE, "chef": ECRITURE},
    "journal": {"everyone": FERME, "adjoint": ECRITURE, "chef": ECRITURE},
    "annonces": {"everyone": FERME, "joueur": LECTURE, "adjoint": ECRITURE, "chef": ECRITURE},
    "discussion": {"everyone": FERME, "joueur": ECRITURE, "adjoint": ECRITURE, "chef": ECRITURE},
    "Salon vocal": {"everyone": FERME, "joueur": VOCAL, "adjoint": VOCAL, "chef": VOCAL},
}


@pytest.mark.parametrize("nom", ATTENDUS)
def test_droits_d_un_salon(nom):
    assert droits_salon(CONFIG, SALONS[nom]) == ATTENDUS[nom]


def test_une_categorie_est_reservee_au_staff():
    assert droits_categorie(CONFIG, CATEGORIES["Accueil"]) == {
        "everyone": FERME, "adjoint": ECRITURE, "chef": ECRITURE}


def test_une_categorie_vocale_donne_des_droits_vocaux():
    assert droits_categorie(CONFIG, CATEGORIES["Vocal"]) == {
        "everyone": FERME, "adjoint": VOCAL, "chef": VOCAL}


def test_une_specialite_n_ouvre_aucun_salon():
    for salon in SALONS.values():
        assert not {"economie", "attaque"} & set(droits_salon(CONFIG, salon))


CONSEIL = frozenset({"manage_messages", "pin_messages", "kick_members"})


@pytest.mark.parametrize(("administrateur", "direction"), [
    (True, frozenset({"administrator"})),
    (False, CONSEIL),  # le bot ne peut pas donner un droit qu'il n'a pas
])
def test_droits_globaux_des_roles(administrateur, direction):
    assert {r.cle: droits_role(CONFIG, r.cle, administrateur) for r in CONFIG.roles} == {
        "nouveau": frozenset(), "visiteur": frozenset(), "joueur": frozenset(),
        "economie": frozenset(), "attaque": frozenset(),
        "adjoint": CONSEIL,
        "chef": direction,
    }


def test_dans_un_salon_ouvert_a_tous_seul_le_staff_joint_des_fichiers():
    ouvert = dataclasses.replace(SALONS["regles"], lecture_seule=False)
    assert droits_salon(CONFIG, ouvert) == {
        "everyone": ECRITURE | {"attach_files": False},
        "adjoint": STAFF_SALON_PUBLIC, "chef": STAFF_SALON_PUBLIC}


@pytest.mark.parametrize("cle", ["everyone", "zzz"])
def test_les_droits_d_un_role_hors_configuration_ne_sont_pas_inventes(cle):
    with pytest.raises(ValueError, match=cle):
        droits_role(CONFIG, cle, True)


ACCES_TEXTE = {"view_channel": True, "send_messages": True, "read_message_history": True, "embed_links": True}


def test_le_bot_a_son_propre_acces_a_chaque_salon():
    """Sans lui, le refus posé sur @everyone enfermerait le bot dehors."""
    acces = {nom: acces_bot_salon(CONFIG, s) for nom, s in SALONS.items()}
    assert acces["journal"] == acces["discussion"] == ACCES_TEXTE
    assert acces["regles"] == ACCES_TEXTE | {"create_instant_invite": True}  # salon d'invitation
    assert acces["defense"] == ACCES_TEXTE | {"mention_everyone": True}  # salon d'alerte
    assert acces["Salon vocal"] == {"view_channel": True, "connect": True}


def test_acces_du_bot_aux_categories():
    assert acces_bot_categorie(CATEGORIES["Gestion"]) == {"view_channel": True}
    assert acces_bot_categorie(CATEGORIES["Vocal"]) == {"view_channel": True, "connect": True}


def test_le_bot_permanent_a_une_liste_courte():
    assert droits_bot(CONFIG).permanent == {
        "view_channel", "send_messages", "read_message_history", "embed_links", "manage_roles",
        "create_instant_invite"}


def test_l_installation_demande_tout_ce_que_le_kit_regle_et_rien_de_plus():
    # Discord refuse au bot de régler une permission qu'il n'a pas.
    regles = set()
    for salon in SALONS.values():
        for droits in (*droits_salon(CONFIG, salon).values(), acces_bot_salon(CONFIG, salon)):
            regles |= set(droits)
    for categorie in CONFIG.categories:
        for droits in (*droits_categorie(CONFIG, categorie).values(), acces_bot_categorie(categorie)):
            regles |= set(droits)
    for role in CONFIG.roles:
        regles |= droits_role(CONFIG, role.cle, False)
    propres = {"manage_guild", "manage_channels", "manage_roles"}
    assert droits_bot(CONFIG).installation == regles | propres
    assert "administrator" not in droits_bot(CONFIG).installation


def test_les_webhooks_ne_sont_demandes_que_si_besoin():
    assert "manage_webhooks" not in droits_bot(CONFIG).installation
    assert droits_bot(CONFIG, webhooks=True).installation - droits_bot(CONFIG).installation == {"manage_webhooks"}


def test_chaque_droit_demande_a_son_nom_affiche_par_discord():
    import discord
    demandes = droits_bot(CONFIG, webhooks=True).installation
    assert demandes <= set(NOMS_DISCORD)
    assert demandes | set(DROITS_RETIRES_A_TOUS) <= set(discord.Permissions.VALID_FLAGS)


def test_droits_retires_a_tous():
    assert set(DROITS_RETIRES_A_TOUS) == {
        "administrator", "manage_channels", "manage_roles", "manage_guild", "manage_webhooks",
        "manage_messages", "kick_members", "ban_members", "manage_threads", "moderate_members",
        "create_instant_invite", "mention_everyone"}
