from pathlib import Path

from conftest import EXEMPLE
from discord_alliance_kit.configuration import charger
from discord_alliance_kit.plan import rendre_guide, rendre_plan

ATTENDU = Path(__file__).parent / "donnees" / "plan_exemple.txt"


def test_plan_de_l_exemple_neutre():
    assert rendre_plan(charger(EXEMPLE)) == ATTENDU.read_text(encoding="utf-8")


def test_un_guide_se_termine_par_son_marqueur():
    config = charger(EXEMPLE)
    regles = config.categories[0].salons[0]
    assert rendre_guide(config, regles) == (
        "**Bienvenue**\n"
        "Utilisez votre pseudo de jeu exact comme pseudo de serveur.\n"
        "Ne publiez jamais de mot de passe.\n\n"
        "-# [EXM:guide:regles]")


def test_un_salon_sans_guide_n_a_pas_de_message():
    config = charger(EXEMPLE)
    assert rendre_guide(config, config.categories[1].salons[0]) is None
