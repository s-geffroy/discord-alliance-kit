"""Non-régression : le kit donne les mêmes résultats que le script v1.0.

Le script et sa configuration équivalente sont privés. Ils se placent dans
.reference/ (v1.py et config.yaml), ignoré par Git. Sans eux, ces tests sont
ignorés et signalés comme tels. Voir specs/SOURCES.md.
"""
import ast
import asyncio
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import discord
import pytest

from discord_alliance_kit.configuration import charger
from discord_alliance_kit.permissions import droits_categorie, droits_role, droits_salon
from discord_alliance_kit.plan import rendre_guide, rendre_plan

REFERENCE = Path(__file__).resolve().parent.parent / ".reference"
SCRIPT, YAML = REFERENCE / "v1.py", REFERENCE / "config.yaml"

pytestmark = pytest.mark.skipif(
    not (SCRIPT.is_file() and YAML.is_file()),
    reason="témoin v1.0 absent : la non-régression n'est PAS vérifiée")


@pytest.fixture(scope="module")
def config():
    return charger(YAML)


@pytest.fixture(scope="module")
def v1():
    """Constantes du script et fonctions internes de son main(), sans lancer le bot."""
    arbre = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    principal = next(n for n in arbre.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    extraits = [n for n in arbre.body if isinstance(n, ast.Assign)] + [
        n for n in principal.body
        if getattr(n, "name", "") in ("overwrite", "role_permissions", "ensure_message")]
    espace = {
        "discord": discord,
        "guild": SimpleNamespace(default_role="everyone"),
        "client": SimpleNamespace(user=SimpleNamespace(id=1)),
        "allowed": None,
    }
    exec(compile(ast.Module(extraits, []), str(SCRIPT), "exec"), espace)
    espace["roles"] = {cle: cle for cle in espace["ROLE_SPECS"]}
    return SimpleNamespace(**espace)


def en_objets(droits):
    return {cle: discord.PermissionOverwrite(**d) for cle, d in droits.items()}


def salons(config):
    return [s for c in config.categories for s in c.salons]


def test_plan_identique_octet_pour_octet(config):
    fini = subprocess.run([sys.executable, "-I", str(SCRIPT), "--plan"], capture_output=True, check=True)
    assert rendre_plan(config).encode("utf-8") == fini.stdout


def test_roles_identiques(config, v1):
    assert [(r.cle, r.nom, r.couleur) for r in config.roles] == [
        (cle, nom, couleur) for cle, (nom, couleur) in v1.ROLE_SPECS.items()]
    for cle in v1.ROLE_SPECS:
        attendu = {nom for nom, actif in v1.role_permissions(cle) if actif}
        assert droits_role(config, cle) == attendu


def test_salons_et_droits_identiques(config, v1):
    origine = [s for specs in v1.LAYOUT.values() for s in specs]
    assert len(origine) == len(salons(config)) == 15
    for (nom, acces, genre, sujet, lecture_seule), salon in zip(origine, salons(config), strict=True):
        assert (salon.nom, salon.sujet, salon.vocal) == (nom, sujet, genre == "voice")
        assert en_objets(droits_salon(config, salon)) == v1.overwrite(acces, lecture_seule, genre == "voice"), nom


def test_droits_des_categories_identiques(config, v1):
    assert [c.nom for c in config.categories] == list(v1.LAYOUT)
    for categorie in config.categories:
        vocale = all(genre == "voice" for _, _, genre, _, _ in v1.LAYOUT[categorie.nom])
        assert en_objets(droits_categorie(config, categorie)) == v1.overwrite(v1.STAFF, voice=vocale)


def test_guides_identiques(config, v1):
    """Compare au message que le script v1.0 enverrait réellement."""
    def message_v1(nom):
        envoyes = []

        async def historique():
            for rien in ():
                yield rien

        async def envoyer(contenu, **_):
            envoyes.append(contenu)
            return SimpleNamespace(pinned=True)

        salon = SimpleNamespace(name=nom, history=lambda **_: historique(), send=envoyer)
        asyncio.run(v1.ensure_message(salon, v1.MESSAGES[nom]))
        return envoyes[0]

    guides = {s.nom: rendre_guide(config, s) for s in salons(config) if s.guide}
    assert len(guides) == 13
    assert guides == {nom: message_v1(nom) for nom in v1.MESSAGES}
