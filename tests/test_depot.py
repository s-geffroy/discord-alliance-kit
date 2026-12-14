"""Le dépôt porte à la fois un paquet Python et un site Jekyll public."""
import re
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
FICHIERS_DU_SITE = {"index.md", "404.html", "_config.yml", "_posts", "_drafts", "assets"}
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


def test_le_temoin_prive_est_ignore_par_git_et_par_docker():
    for fichier in (".gitignore", ".dockerignore"):
        assert ".reference/" in (RACINE / fichier).read_text(encoding="utf-8").splitlines()


def test_les_fichiers_prives_probables_sont_ignores_par_git():
    lignes = (RACINE / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert {".env*", "*.env", ".reference*", "/state/", "/*alliance*.yaml"} <= set(lignes)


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


def test_le_menu_du_site_ne_montre_pas_la_page_d_erreur():
    # Sans « header_pages », le thème minima met toutes les pages titrées au menu.
    config = yaml.safe_load((RACINE / "_config.yml").read_text(encoding="utf-8"))
    assert config.get("header_pages"), "menu non défini"
    assert "404.html" not in config["header_pages"]
    assert all((RACINE / page).is_file() for page in config["header_pages"])
