import os
import shutil
import subprocess
import sys
from importlib.util import find_spec

import pytest

from conftest import EXEMPLE
from discord_alliance_kit import __version__
from test_depot import RACINE


@pytest.mark.skipif(find_spec("setuptools") is None,
                    reason="setuptools absent de l'image de test : le paquet n'est PAS vérifié, reconstruisez-la")
def test_le_paquet_installe_fonctionne_sans_le_depot(tmp_path):
    source, cible = tmp_path / "source", tmp_path / "cible"
    source.mkdir()
    for nom in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy(RACINE / nom, source)
    shutil.copytree(RACINE / "src", source / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-index", "--no-build-isolation", "--no-deps",
                    "--disable-pip-version-check", "--target", cible, source],
                   check=True, capture_output=True, cwd=tmp_path)
    env = {k: v for k, v in os.environ.items() if not k.startswith("DISCORD_")} | {"PYTHONPATH": str(cible)}

    def lancer(*args):
        return subprocess.run([cible / "bin" / "discord-alliance-kit", *args], env=env, cwd=tmp_path,
                              capture_output=True, text=True)
    assert lancer("--version").stdout.strip() == __version__
    assert "[EXM]" in lancer("--config", EXEMPLE, "--plan").stdout
    assert "oauth2/authorize" in lancer("--config", EXEMPLE, "--lien-bot", "123456789012345678").stdout
    # Les modules de connexion sont bien dans le paquet : seul le token manque.
    fini = lancer("--config", EXEMPLE, "--bot-only", "--guild-id", "123456789012345678")
    assert fini.returncode == 2 and "Token absent" in fini.stderr
