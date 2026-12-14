"""Le dépôt porte à la fois un paquet Python et un site Jekyll public."""
import re
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
PAGES = {"installation.md", "configuration.md", "securite.md"}
FICHIERS_DU_SITE = PAGES | {"index.md", "404.html", "_config.yml", "_posts", "_drafts", "_includes", "assets"}
EXCLUSIONS_D_ORIGINE = {
    "CLAUDE.md", "README.md", "app.yaml", "compose.yaml", "specs", "vendor", "Gemfile", "Gemfile.lock",
}


def exclusions():
    config = yaml.safe_load((RACINE / "_config.yml").read_text(encoding="utf-8"))
    return {entree.rstrip("/") for entree in config["exclude"]}


def test_rien_hors_du_site_n_est_publie_par_jekyll():
    # Jekyll ignore de lui-même les noms qui commencent par un point.
    visibles = {p.name for p in RACINE.iterdir() if not p.name.startswith(".")}
    assert visibles - FICHIERS_DU_SITE - exclusions() == set()


def test_les_exclusions_d_origine_sont_conservees():
    assert EXCLUSIONS_D_ORIGINE <= exclusions()


def test_les_fichiers_de_travail_locaux_sont_ignores_par_git_et_par_docker():
    for fichier in (".gitignore", ".dockerignore"):
        assert ".reference/" in (RACINE / fichier).read_text(encoding="utf-8").splitlines()


def test_les_fichiers_prives_probables_sont_ignores_par_git():
    lignes = (RACINE / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert {".env*", "*.env", ".reference*", "/state/", "/*alliance*.yaml", "token*"} <= set(lignes)
    assert "token*" in (RACINE / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert "token*" in exclusions()


def test_chaque_agent_ou_skill_repris_d_un_tiers_a_sa_licence():
    claude = RACINE / ".claude"
    manquantes = []
    for fichier in [*claude.glob("skills/*/SKILL.md"), *claude.glob("agents/*.md")]:
        origine = re.search(r"Importe de https://github\.com/([\w.-]+)/([\w.-]+)", fichier.read_text(encoding="utf-8"))
        if origine and not (fichier.parent / "LICENSE.txt").is_file() \
                and not (claude / "LICENCES" / f"{origine[1]}_{origine[2]}.txt").is_file():
            manquantes.append(str(fichier.relative_to(claude)))
    assert manquantes == []


def test_le_site_n_a_plus_de_valeur_provisoire():
    config = yaml.safe_load((RACINE / "_config.yml").read_text(encoding="utf-8"))
    assert config["url"] == "https://s-geffroy.github.io"
    assert config["baseurl"] == "/discord-alliance-kit"
    assert "Une ligne pour dire" not in config["description"] and config["author"] != "Auteur"
    assert "Remplace ce texte" not in (RACINE / "index.md").read_text(encoding="utf-8")


def test_le_menu_du_site_ne_contient_que_des_liens_choisis():
    # Le menu d'origine de minima liste toutes les pages titrées, 404 comprise.
    config = yaml.safe_load((RACINE / "_config.yml").read_text(encoding="utf-8"))
    entete = (RACINE / "_includes" / "header.html").read_text(encoding="utf-8")
    assert "site.menu" in entete and "site.pages" not in entete
    assert config["menu"]
    for lien in config["menu"]:
        assert lien["titre"] and "404" not in lien["url"] and lien["url"] != "/"


def test_le_site_declare_une_icone_d_onglet():
    tete = (RACINE / "_includes" / "head.html").read_text(encoding="utf-8")
    assert '<link rel="icon" type="image/svg+xml" href="{{ "/assets/icone.svg" | relative_url }}">' in tete
    assert (RACINE / "assets" / "icone.svg").is_file()
    for attendu in ("{%- seo -%}", "{%- feed_meta -%}", "/assets/main.css"):
        assert attendu in tete


def test_chaque_page_du_menu_existe_et_chaque_page_est_au_menu():
    config = yaml.safe_load((RACINE / "_config.yml").read_text(encoding="utf-8"))
    adresses = set()
    for page in PAGES:
        entete = yaml.safe_load((RACINE / page).read_text(encoding="utf-8").split("---")[1])
        assert entete["layout"] == "page" and entete["title"]
        adresses.add(entete["permalink"])
    assert {lien["url"] for lien in config["menu"] if lien["url"].startswith("/")} == adresses


def test_la_documentation_suit_le_code():
    """Options, permissions, commandes et textes cités par les pages."""
    import discord  # noqa: F401  (chargé par les modules vérifiés)
    from conftest import EXEMPLE
    from discord_alliance_kit import __version__
    from discord_alliance_kit.configuration import COMMANDES, TEXTES_PAR_DEFAUT, charger
    from discord_alliance_kit.permissions import NOMS_DISCORD, droits_bot
    lire = {p: (RACINE / p).read_text(encoding="utf-8") for p in PAGES | {"CHANGELOG.md"}}
    for droit in droits_bot(charger(EXEMPLE)).permanent:
        assert NOMS_DISCORD[droit] in lire["securite.md"], droit
    for nom in (*COMMANDES, *TEXTES_PAR_DEFAUT):
        assert f"`{nom}`" in lire["configuration.md"], nom
    aide = (RACINE / "src/discord_alliance_kit/cli.py").read_text(encoding="utf-8")
    options = set(re.findall(r'"(--[a-z-]+)"', aide))
    citees = set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", " ".join(lire.values()))) - {"--upgrade", "--force-reinstall"}
    assert citees <= options and options - {"--version"} <= set(re.findall(r"--[a-z-]+", lire["installation.md"]))
    assert f"## {__version__}" in lire["CHANGELOG.md"]
    for page in (lire["installation.md"], (RACINE / "README.md").read_text(encoding="utf-8")):
        assert set(re.findall(r"discord-alliance-kit@v(\S+)", page)) == {__version__}


def test_l_exemple_yaml_de_la_documentation_est_accepte():
    from discord_alliance_kit.configuration import analyser
    page = (RACINE / "configuration.md").read_text(encoding="utf-8")
    analyser(re.search(r"```yaml\n(alliance:.*?)```", page, re.DOTALL)[1])
