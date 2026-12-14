import asyncio
import os
import pty
import signal
import subprocess
import sys
import time
from pathlib import Path

import aiohttp
import discord
import pytest

from conftest import EXEMPLE
from discord_alliance_kit import cli, execution
from discord_alliance_kit.bot import Relais
from discord_alliance_kit.configuration import charger
from discord_alliance_kit.permissions import droits_bot
from faux_discord import ROLE_BOT, SERVEUR, FauxDiscord, bits
from test_installation import MINIMUM, lancer

CONFIG = charger(EXEMPLE)
TOKEN = "faux-token-pour-les-tests"


@pytest.fixture
def faux(monkeypatch):
    """Connexion simulée : `start` donne au client l'état du faux serveur, puis attend."""
    faux = FauxDiscord(MINIMUM)
    faux.apres_connexion = None

    async def start(self, token, **_):
        assert token == TOKEN
        await faux.connecter(self)
        self._connection.call_handlers("ready")
        self.dispatch("ready")
        if faux.apres_connexion:
            await faux.apres_connexion(self)
        await asyncio.Event().wait()
    monkeypatch.setattr(Relais, "start", start)
    monkeypatch.setattr(Relais, "latency", 0.1)
    monkeypatch.setenv("DISCORD_BOT_TOKEN", TOKEN)
    monkeypatch.delenv("DISCORD_BOT_TOKEN_FILE", raising=False)
    monkeypatch.setenv("DISCORD_GUILD_ID", str(SERVEUR))
    return faux


def executer(*args):
    return cli.main(["--config", str(EXEMPLE), *args])


def arreter_apres(faux, condition):
    """Envoie SIGTERM à ce processus dès que la condition est vraie."""
    async def attendre(client):
        limite = time.monotonic() + 10
        while not condition(client):
            assert time.monotonic() < limite, "condition jamais remplie"
            await asyncio.sleep(0)
        os.kill(os.getpid(), signal.SIGTERM)
    faux.apres_connexion = attendre


def test_installer_avec_yes_puis_quitter(faux, capsys):
    assert executer("--installer", "--yes") == 0
    sortie = capsys.readouterr()
    assert "Serveur neuf" in sortie.out and str(SERVEUR) in sortie.out
    assert "Installation terminée" in sortie.out and "Administrateur" in sortie.out
    assert faux.commandes == []  # le bot permanent n'a pas démarré
    assert TOKEN not in sortie.out + sortie.err


@pytest.mark.parametrize(("saisie", "installe"), [("INSTALLER", True), ("oui", False), ("installer", False), ("", False)])
def test_la_confirmation_demande_le_mot_exact(faux, capsys, monkeypatch, saisie, installe):
    monkeypatch.setattr(cli, "_est_un_terminal", lambda: True)

    async def repondre(question):
        return saisie if "INSTALLER" in question else ""
    monkeypatch.setattr(cli, "_demander", repondre)
    assert executer("--installer") == 0
    assert bool(faux.ecritures) is installe
    assert ("annulée" in capsys.readouterr().out) is not installe


def test_sans_terminal_ni_yes_rien_n_est_tente(faux, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_est_un_terminal", lambda: False)
    assert executer("--installer") == 2
    assert "--yes" in capsys.readouterr().err
    assert faux.client is None


def test_run_installe_puis_reste_en_ligne_jusqu_a_sigterm(faux, capsys, tmp_path):
    battement = tmp_path / "battement"
    arreter_apres(faux, lambda c: c.en_service and battement.exists())
    assert executer("--run", "--yes", "--battement", str(battement)) == 0
    assert len(faux.commandes) == 6
    assert faux.messages[faux.salon("journal")][-1]["content"] == CONFIG.textes["bot_en_ligne"]


def test_bot_only_n_installe_rien(faux, capsys):
    lancer(faux)
    faux.ecritures = []
    arreter_apres(faux, lambda c: c.en_service)
    assert executer("--bot-only") == 0
    assert [e[1].split("/")[-1] for e in faux.ecritures][0] == "commands"
    assert not [e for e in faux.ecritures if e[0] == "PATCH"]


def test_bot_only_sur_un_serveur_non_installe(faux, capsys):
    assert executer("--bot-only") == 1
    assert "--installer" in capsys.readouterr().err
    assert faux.ecritures == []


def test_bot_only_signale_un_droit_perdu(faux, capsys):
    lancer(faux)
    faux.roles[ROLE_BOT]["permissions"] = str(
        bits(*droits_bot(CONFIG).permanent - {"manage_roles"}))
    faux.ajouter_membre(50, "x", [faux.role("Joueur")])
    arreter_apres(faux, lambda c: c.en_service)
    assert executer("--bot-only") == 0
    assert "Gérer les rôles" in capsys.readouterr().out


def test_arret_pendant_l_installation(faux, capsys):
    arreter_apres(faux, lambda c: len(faux.ecritures) > 3)
    assert executer("--installer", "--yes") == 1
    assert "relancez" in capsys.readouterr().err.lower()


def test_serveur_introuvable(faux, capsys, monkeypatch):
    monkeypatch.setenv("DISCORD_GUILD_ID", "123456789012345678")
    assert executer("--installer", "--yes") == 1
    assert "--lien-bot" in capsys.readouterr().err


def test_un_refus_de_l_installation_donne_le_code_1(faux, capsys):
    faux.ajouter_role("Chef", 2)
    assert executer("--installer", "--yes") == 1
    assert "« Chef »" in capsys.readouterr().err


def reponse(statut, raison):
    from types import SimpleNamespace
    return SimpleNamespace(status=statut, reason=raison)


@pytest.mark.parametrize(("erreur", "attendu"), [
    (discord.LoginFailure("Improper token"), "Token refusé"),
    (discord.PrivilegedIntentsRequired(None), "Server Members Intent"),
    (aiohttp.ClientConnectionError("x"), "Connexion à Discord impossible"),
    (AttributeError("'NoneType' object has no attribute 'sequence'"), "Connexion à Discord impossible"),
    (discord.DiscordServerError(reponse(503, "Service Unavailable"), "x"), "Connexion à Discord impossible"),
])
def test_une_connexion_impossible_donne_une_phrase_et_le_code_1(faux, capsys, monkeypatch, erreur, attendu):
    async def start(self, token, **_):
        raise erreur
    monkeypatch.setattr(Relais, "start", start)
    assert executer("--bot-only") == 1
    err = capsys.readouterr().err
    assert attendu in err and "Traceback" not in err and TOKEN not in err


def test_une_connexion_perdue_definitivement_arrete_le_bot(faux, capsys):
    lancer(faux)

    async def perdre(client):
        while not client.en_service:
            await asyncio.sleep(0.01)
        raise discord.LoginFailure("token révoqué")
    faux.apres_connexion = perdre
    assert executer("--bot-only") == 1
    assert "Token refusé" in capsys.readouterr().err


def test_une_erreur_de_discord_pendant_l_installation_est_expliquee(faux, capsys, monkeypatch):
    async def refuser(*_, **__):
        raise discord.Forbidden(reponse(403, "Forbidden"), {"code": 50013, "message": "Missing Permissions"})
    monkeypatch.setattr(execution, "installer", refuser)
    assert executer("--installer", "--yes") == 1
    err = capsys.readouterr().err
    assert "403" in err and "50013" in err and "relancez" in err


# --- battement ------------------------------------------------------------------

def test_le_battement_s_arrete_quand_discord_ne_repond_plus(tmp_path, monkeypatch):
    monkeypatch.setattr(execution, "PERIODE_BATTEMENT", 0.01)
    fichier = tmp_path / "battement"

    class Client:
        latency = float("inf")
        pret = asyncio.Event()

        @staticmethod
        def is_ready():
            return True

    async def scenario():
        Client.pret.set()
        tache = asyncio.create_task(execution._battre(Client, fichier))
        await asyncio.sleep(0.05)
        assert not fichier.exists()
        Client.latency = 0.1
        await asyncio.sleep(0.05)
        assert fichier.exists()
        Client.latency = float("nan")
        await asyncio.sleep(0.03)
        fichier.unlink()
        await asyncio.sleep(0.05)
        assert not fichier.exists()
        tache.cancel()
    asyncio.run(scenario())


def test_un_battement_impossible_a_ecrire_arrete_le_bot(faux, capsys, tmp_path):
    lancer(faux)
    assert executer("--bot-only", "--battement", str(tmp_path / "absent" / "x")) == 1
    assert "--battement" in capsys.readouterr().err


# --- ligne de commande -------------------------------------------------------------

@pytest.mark.parametrize("args", [
    [], ["--plan", "--run"], ["--plan", "--webhooks"], ["--bot-only", "--icon", "x.png"], ["--bot-only", "--yes"],
    ["--installer", "--yes", "--battement", "x"], ["--run", "--webhooks"], ["--lien-bot", "abc"], ["--lien-bot", "12"],
])
def test_usage_refuse(args, capsys):
    with pytest.raises(SystemExit) as info:
        executer(*args)
    assert info.value.code == 2


def test_reglages_absents(faux, capsys, monkeypatch, tmp_path):
    monkeypatch.delenv("DISCORD_GUILD_ID")
    assert executer("--bot-only") == 2
    assert "--guild-id" in capsys.readouterr().err
    monkeypatch.delenv("DISCORD_BOT_TOKEN")
    assert executer("--bot-only", "--guild-id", str(SERVEUR)) == 2
    assert "Token absent" in capsys.readouterr().err


def test_icone(faux, capsys, tmp_path):
    image = tmp_path / "i.png"
    assert executer("--installer", "--yes", "--icon", str(image)) == 2
    image.write_bytes(b"<svg/>")
    assert executer("--installer", "--yes", "--icon", str(image)) == 2
    assert "PNG" in capsys.readouterr().err
    assert faux.client is None
    image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 20)
    assert executer("--installer", "--yes", "--icon", str(image)) == 0
    assert faux.serveur["icon"]


def test_lien_bot_hors_ligne_et_sans_token(capsys, monkeypatch):
    monkeypatch.delenv("DISCORD_BOT_TOKEN", raising=False)
    for args, webhooks in (([], False), (["--webhooks"], True)):
        assert executer("--lien-bot", "123456789012345678", *args) == 0
        lien = capsys.readouterr().out.strip()
        droits = bits(*droits_bot(CONFIG, webhooks).installation)
        assert lien == ("https://discord.com/oauth2/authorize?client_id=123456789012345678"
                        f"&scope=bot+applications.commands&permissions={droits}")


def test_sigterm_arrete_un_vrai_processus_meme_en_attente_de_reconnexion(tmp_path):
    programme = tmp_path / "p.py"
    programme.write_text(
        "import asyncio, sys\n"
        "from discord_alliance_kit.bot import Relais\n"
        "from discord_alliance_kit.cli import main\n"
        "async def start(self, token, **k):\n"
        "    await self._async_setup_hook()\n"
        "    print('attente', flush=True)\n"
        "    await asyncio.sleep(1000)\n"
        "Relais.start = start\n"
        f"sys.exit(main(['--config', {str(EXEMPLE)!r}, '--bot-only', '--guild-id', '{SERVEUR}']))\n")
    with subprocess.Popen([sys.executable, str(programme)], stdout=subprocess.PIPE, text=True,
                          env=os.environ | {"DISCORD_BOT_TOKEN": TOKEN}) as processus:
        assert processus.stdout.readline() == "attente\n"
        debut = time.monotonic()
        processus.send_signal(signal.SIGTERM)
        assert processus.wait(timeout=10) == 0
        assert time.monotonic() - debut < 5


@pytest.mark.parametrize("geste", ["INSTALLER", "SIGTERM", "SIGINT"])
def test_confirmation_dans_un_vrai_terminal(tmp_path, geste):
    """Un arrêt pendant la saisie termine vraiment le processus."""
    programme = tmp_path / "p.py"
    programme.write_text(
        f"import asyncio, sys; sys.path.insert(0, {str(Path(__file__).parent)!r})\n"
        "from faux_discord import FauxDiscord\n"
        "from discord_alliance_kit.bot import Relais\n"
        "from discord_alliance_kit.cli import main\n"
        "async def start(self, token, **k):\n"
        "    await FauxDiscord().connecter(self)\n"
        "    self.dispatch('ready')\n"
        "    await asyncio.sleep(1000)\n"
        "Relais.start = start\n"
        f"sys.exit(main(['--config', {str(EXEMPLE)!r}, '--installer', '--guild-id', '{SERVEUR}']))\n")
    maitre, esclave = pty.openpty()
    try:
        with subprocess.Popen([sys.executable, str(programme)], stdin=esclave, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, env=os.environ | {"DISCORD_BOT_TOKEN": TOKEN}) as processus:
            lu = b""
            while b"continuer : " not in lu:
                morceau = processus.stdout.read1()
                assert morceau, lu
                lu += morceau
            if geste == "INSTALLER":
                os.write(maitre, b"INSTALLER\n\n")
            else:
                processus.send_signal(getattr(signal, geste))
            try:
                suite = processus.communicate(timeout=10)[0].decode()
            except subprocess.TimeoutExpired:
                processus.kill()
                raise
        if geste == "INSTALLER":
            assert processus.returncode == 0 and "Installation terminée" in suite
        else:
            assert processus.returncode == 1 and "rien n'a été modifié" in suite
    finally:
        os.close(maitre)
        os.close(esclave)


def test_le_retrait_du_bot_arrete_le_programme(faux, capsys):
    lancer(faux)

    async def retirer(client):
        while not client.en_service:
            await asyncio.sleep(0)
        client._connection.parse_guild_delete({"id": str(SERVEUR)})
    faux.apres_connexion = retirer
    assert executer("--bot-only") == 1
    assert "retiré du serveur" in capsys.readouterr().err


def test_run_fait_une_pause_pour_donner_les_roles_dans_discord(faux, capsys, monkeypatch):
    faux.ajouter_membre(50, "ancien")
    questions = []

    async def repondre(question):
        questions.append(question)
        if "INSTALLER" in question:
            return "INSTALLER"
        # Pendant la pause, le propriétaire donne un rôle dans Discord.
        faux.membres[50]["roles"] = [str(faux.role("Joueur"))]
        return ""
    monkeypatch.setattr(cli, "_est_un_terminal", lambda: True)
    monkeypatch.setattr(cli, "_demander", repondre)
    arreter_apres(faux, lambda c: c.en_service)
    assert executer("--run") == 0
    assert len(questions) == 2 and "Entrée" in questions[1]
    assert "Joueur" in capsys.readouterr().out
    assert faux.membres[50]["roles"] == [str(faux.role("Joueur"))]  # et non candidat


def test_avec_yes_il_n_y_a_pas_de_pause(faux, monkeypatch):
    async def interdit(_):
        raise AssertionError("question posée")
    monkeypatch.setattr(cli, "_demander", interdit)
    assert executer("--installer", "--yes") == 0
