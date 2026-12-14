import pytest

from discord_alliance_kit.environnement import ErreurEnvironnement, lire_serveur, lire_token

FAUX = "faux-token-pour-les-tests"


def test_token_par_variable():
    assert lire_token({"DISCORD_BOT_TOKEN": f" {FAUX}\n"}) == FAUX


def test_token_par_fichier_avec_retour_a_la_ligne(tmp_path):
    fichier = tmp_path / "token"
    fichier.write_text(f"{FAUX}\r\n", encoding="utf-8")
    assert lire_token({"DISCORD_BOT_TOKEN_FILE": str(fichier)}) == FAUX


def refus(env):
    with pytest.raises(ErreurEnvironnement) as info:
        lire_token(env)
    assert FAUX not in str(info.value)
    assert info.value.__cause__ is None and info.value.__suppress_context__ or info.value.__context__ is None
    return str(info.value)


def test_token_absent_ou_vide(tmp_path):
    assert "DISCORD_BOT_TOKEN_FILE" in refus({})
    assert "vide" in refus({"DISCORD_BOT_TOKEN": "  "})
    (tmp_path / "vide").write_text("\n")
    assert "vide" in refus({"DISCORD_BOT_TOKEN_FILE": str(tmp_path / "vide")})


def test_deux_sources_sont_refusees(tmp_path):
    assert "une seule" in refus({"DISCORD_BOT_TOKEN": FAUX, "DISCORD_BOT_TOKEN_FILE": "x"})


def test_fichier_illisible(tmp_path):
    assert "illisible" in refus({"DISCORD_BOT_TOKEN_FILE": str(tmp_path / "absent")})
    assert "illisible" in refus({"DISCORD_BOT_TOKEN_FILE": str(tmp_path)})
    (tmp_path / "binaire").write_bytes(b"\xff\xfe\x00")
    assert "illisible" in refus({"DISCORD_BOT_TOKEN_FILE": str(tmp_path / "binaire")})


def test_un_token_contenant_un_espace_est_refuse_sans_etre_cite():
    assert "espace" in refus({"DISCORD_BOT_TOKEN": f"Bot {FAUX}"})


def test_un_token_avec_un_caractere_imprevu_est_refuse():
    # Sinon l'erreur viendrait de la connexion, avec le token sous la main.
    assert "caractère" in refus({"DISCORD_BOT_TOKEN": f"{FAUX}é"})


SERVEUR = "123456789012345678"


def test_serveur_par_option_ou_par_variable():
    assert lire_serveur(SERVEUR, {}) == int(SERVEUR)
    assert lire_serveur(None, {"DISCORD_GUILD_ID": f" {SERVEUR} "}) == int(SERVEUR)
    assert lire_serveur(SERVEUR, {"DISCORD_GUILD_ID": SERVEUR}) == int(SERVEUR)


@pytest.mark.parametrize(("option", "env", "attendu"), [
    (None, {}, "--guild-id"),
    (None, {"DISCORD_GUILD_ID": ""}, "--guild-id"),
    ("mon serveur", {}, "17 à 20 chiffres"),
    ("123", {}, "17 à 20 chiffres"),
    (SERVEUR, {"DISCORD_GUILD_ID": "876543210987654321"}, "différents"),
])
def test_serveur_refuse(option, env, attendu):
    with pytest.raises(ErreurEnvironnement, match=attendu):
        lire_serveur(option, env)
