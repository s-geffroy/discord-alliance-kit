"""Table des droits écrite à la main, sur l'exemple neutre."""
import dataclasses

import pytest

from conftest import EXEMPLE
from discord_alliance_kit.configuration import charger
from discord_alliance_kit.permissions import droits_categorie, droits_role, droits_salon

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


def test_droits_globaux_des_roles():
    assert {r.cle: droits_role(CONFIG, r.cle) for r in CONFIG.roles} == {
        "nouveau": frozenset(), "visiteur": frozenset(), "joueur": frozenset(),
        "economie": frozenset(), "attaque": frozenset(),
        "adjoint": frozenset({"manage_messages", "kick_members"}),
        "chef": frozenset({"administrator"}),
    }


def test_dans_un_salon_ouvert_a_tous_seul_le_staff_joint_des_fichiers():
    ouvert = dataclasses.replace(SALONS["regles"], lecture_seule=False)
    assert droits_salon(CONFIG, ouvert) == {
        "everyone": ECRITURE | {"attach_files": False},
        "adjoint": STAFF_SALON_PUBLIC, "chef": STAFF_SALON_PUBLIC}


@pytest.mark.parametrize("cle", ["everyone", "zzz"])
def test_les_droits_d_un_role_hors_configuration_ne_sont_pas_inventes(cle):
    with pytest.raises(ValueError, match=cle):
        droits_role(CONFIG, cle)
