import os
import subprocess
import sys

import pytest

from conftest import EXEMPLE
from discord_alliance_kit.cli import main
from test_plan import ATTENDU


def test_plan(capsys):
    assert main(["--config", str(EXEMPLE), "--plan"]) == 0
    sortie = capsys.readouterr()
    assert sortie.out == ATTENDU.read_text(encoding="utf-8")


def test_les_modules_actifs_sont_signales_hors_du_plan(capsys):
    main(["--config", str(EXEMPLE), "--plan"])
    assert "pas encore disponibles : fiches, inactifs, classement, operations, ghosting" in capsys.readouterr().err


def test_configuration_refusee(tmp_path, capsys):
    fichier = tmp_path / "x.yaml"
    fichier.write_text("univers: 5\n", encoding="utf-8")
    assert main(["--config", str(fichier), "--plan"]) == 2
    sortie = capsys.readouterr()
    assert sortie.out == ""
    assert "univers : un texte est attendu" in sortie.err


def test_sans_mode_la_commande_est_refusee(capsys):
    with pytest.raises(SystemExit) as info:
        main(["--config", str(EXEMPLE)])
    assert info.value.code == 2


def test_plan_fonctionne_sans_reseau_sans_discord_et_sans_token():
    # Processus neuf : l'import de discord et toute ouverture de socket échouent.
    programme = (
        "import sys, socket\n"
        "sys.modules['discord'] = None\n"
        "def interdit(*a, **k): raise AssertionError('réseau utilisé')\n"
        "socket.socket = socket.create_connection = socket.getaddrinfo = interdit\n"
        "from discord_alliance_kit.cli import main\n"
        f"sys.exit(main(['--config', {str(EXEMPLE)!r}, '--plan']))\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("DISCORD_")}
    fini = subprocess.run([sys.executable, "-c", programme], env=env, capture_output=True, encoding="utf-8")
    assert fini.returncode == 0, fini.stderr
    assert fini.stdout == ATTENDU.read_text(encoding="utf-8")


def test_une_console_qui_n_est_pas_en_utf8_ne_fait_pas_echouer_le_plan():
    fini = subprocess.run(
        [sys.executable, "-m", "discord_alliance_kit", "--config", str(EXEMPLE), "--plan"],
        env=os.environ | {"PYTHONIOENCODING": "cp1252"}, capture_output=True)
    assert fini.returncode == 0, fini.stderr
