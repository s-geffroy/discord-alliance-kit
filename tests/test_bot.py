import asyncio
import dataclasses

import aiohttp
import pytest

from conftest import EXEMPLE
from discord_alliance_kit.bot import Relais, controler_droits
from discord_alliance_kit.configuration import charger
from discord_alliance_kit.installation import lire_structure
from discord_alliance_kit.permissions import droits_bot
from faux_discord import BOT, PROPRIETAIRE, ROLE_BOT, SERVEUR, FauxDiscord, bits
from test_installation import MINIMUM, lancer

CONFIG = charger(EXEMPLE)
PERMANENT = bits(*droits_bot(CONFIG).permanent)
CHEF, ADJOINT, JOUEUR, AUTRE, VISITEUR = 11, 12, 13, 14, 15
PROTEGE = "Ce compte est protégé par la hiérarchie des rôles."


@pytest.fixture
def faux(monkeypatch):
    """Serveur installé, dont le bot n'a plus que ses droits permanents."""
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    faux.roles[ROLE_BOT]["permissions"] = str(PERMANENT)
    for ident, nom, role in ((CHEF, "chef", "Chef"), (ADJOINT, "adjoint", "Adjoint"), (JOUEUR, "joueur", "Joueur"),
                             (AUTRE, "autre", "Joueur"), (VISITEUR, "visiteur", "Visiteur")):
        faux.ajouter_membre(ident, nom, [faux.role(role)])
    faux.ecritures = []
    faux.brancher(monkeypatch)
    return faux


def avec_bot(faux, scenario, config=CONFIG):
    async def deroulement():
        bot = Relais(config, SERVEUR)
        serveur = await faux.connecter(bot)
        await bot.mettre_en_service(await lire_structure(serveur, config))
        return await scenario(bot)
    return asyncio.run(deroulement())


def commander(faux, *args, config=CONFIG, **options):
    return avec_bot(faux, lambda bot: faux.commander(*args, **options), config)


def roles(faux, membre):
    return {faux.roles[int(r)]["name"] for r in faux.membres[membre]["roles"]}


def journal(faux):
    return [m["content"] for m in faux.messages[faux.salon("journal")]]


# --- commandes ----------------------------------------------------------------

def test_les_commandes_sont_enregistrees_sous_les_noms_choisis(faux):
    config = dataclasses.replace(CONFIG, commandes={**CONFIG.commandes, "membre": "accréditer"})
    avec_bot(faux, lambda bot: asyncio.sleep(0), config)
    assert [c["name"] for c in faux.commandes] == [
        "accréditer", "invite", "candidat", "invitation", "specialite", "alerte"]


@pytest.mark.parametrize(("commande", "role"), [
    ("membre", "Joueur"), ("invite", "Visiteur"), ("candidat", "Nouveau")])
@pytest.mark.parametrize("auteur", [ADJOINT, CHEF, PROPRIETAIRE])
def test_le_staff_change_une_accreditation(faux, commande, role, auteur):
    ami = faux.ajouter_role("Ami")
    faux.membres[VISITEUR]["roles"] += [str(ami), str(faux.role("Équipe attaque"))]
    (reponse,) = commander(faux, commande, auteur, VISITEUR)
    assert "visiteur" in reponse and role in reponse
    assert roles(faux, VISITEUR) == {role, "Ami"}  # le rôle étranger au kit est conservé
    assert "visiteur" in journal(faux)[-1] and role in journal(faux)[-1]


@pytest.mark.parametrize("commande", ["membre", "invite", "candidat"])
@pytest.mark.parametrize("auteur", [JOUEUR, VISITEUR])
def test_un_autre_membre_ne_change_aucune_accreditation(faux, commande, auteur):
    assert commander(faux, commande, auteur, AUTRE) == [CONFIG.textes["refus_acces"]]
    assert roles(faux, AUTRE) == {"Joueur"}


@pytest.mark.parametrize("cible", [CHEF, ADJOINT, PROPRIETAIRE, BOT])
@pytest.mark.parametrize("auteur", [ADJOINT, CHEF, PROPRIETAIRE])
def test_le_staff_le_proprietaire_et_les_bots_sont_proteges(faux, cible, auteur):
    avant = roles(faux, cible)
    assert commander(faux, "candidat", auteur, cible) == [PROTEGE]
    assert roles(faux, cible) == avant


@pytest.mark.parametrize(("position", "droits"), [(1, bits("administrator")), (7, 0), (9, 0)],
                         ids=["administrateur", "au-dessus de l'auteur", "au-dessus du bot"])
def test_un_role_etranger_peut_proteger_son_porteur(faux, position, droits):
    faux.membres[AUTRE]["roles"].append(str(faux.ajouter_role("Garde", position, droits)))
    assert commander(faux, "candidat", ADJOINT, AUTRE) == [PROTEGE]


def test_le_proprietaire_ne_peut_pas_demander_au_bot_plus_que_son_rang(faux):
    faux.membres[AUTRE]["roles"].append(str(faux.ajouter_role("Garde", 9)))
    assert commander(faux, "candidat", PROPRIETAIRE, AUTRE) == [PROTEGE]


def test_un_bot_sans_role_ne_devient_pas_membre(faux):
    faux.ajouter_membre(16, "musique", bot=True)
    assert commander(faux, "membre", CHEF, 16) == [PROTEGE]


def test_un_joueur_parti_donne_une_reponse_claire(faux):
    (reponse,) = commander(faux, "membre", ADJOINT, 999)
    assert "n'est plus sur le serveur" in reponse


def test_invitation_reservee_au_staff(faux):
    (reponse,) = commander(faux, "invitation", ADJOINT)
    assert (faux.invitations[-1]["max_age"], faux.invitations[-1]["max_uses"]) == (86400, 1)
    assert faux.invitations[-1]["code"] in reponse
    assert "adjoint" in journal(faux)[-1] and faux.invitations[-1]["code"] not in journal(faux)[-1]
    nombre = len(faux.invitations)
    assert commander(faux, "invitation", JOUEUR) == [CONFIG.textes["refus_acces"]]
    assert len(faux.invitations) == nombre


def test_specialites_proposees(faux):
    avec_bot(faux, lambda bot: asyncio.sleep(0))
    commande = next(c for c in faux.commandes if c["name"] == "specialite")
    assert [c["name"] for c in commande["options"][0]["choices"]] == [
        "Équipe économie", "Équipe attaque", "Toutes", "Aucune"]


def test_specialites_choisies(faux):
    async def scenario(bot):
        quand = [0]
        options = {c["name"]: c["value"] for c in next(
            c for c in faux.commandes if c["name"] == "specialite")["options"][0]["choices"]}
        for choix, attendu in [("Équipe attaque", {"Équipe attaque"}), ("Équipe économie", {"Équipe économie"}),
                               ("Toutes", {"Équipe attaque", "Équipe économie"}), ("Aucune", set())]:
            quand.append(quand[-1] + 10)
            assert len(await faux.commander("specialite", JOUEUR, quand=quand[-1], profil=options[choix])) == 1
            assert roles(faux, JOUEUR) == {"Joueur"} | attendu
        assert await faux.commander("specialite", VISITEUR, profil=options["Toutes"]) == [
            CONFIG.textes["refus_acces"]]
        (reponse,) = await faux.commander("specialite", PROPRIETAIRE, profil=options["Toutes"])
        assert "vous-même" in reponse
    avec_bot(faux, scenario)


def test_sans_specialite_la_commande_n_existe_pas(faux):
    config = dataclasses.replace(CONFIG, fonctions=dataclasses.replace(CONFIG.fonctions, specialites=()))
    avec_bot(faux, lambda bot: asyncio.sleep(0), config)
    assert "specialite" not in [c["name"] for c in faux.commandes]


def test_alerte_ne_mentionne_que_le_role_prevu(faux):
    texte = "@everyone <@12> au secours"
    assert commander(faux, "alerte", JOUEUR, situation=texte) == [CONFIG.textes["alerte_envoyee"]]
    (message,) = faux.messages[faux.salon("defense")]
    attaque = faux.role("Équipe attaque")
    assert f"<@&{attaque}>" in message["content"] and texte in message["content"]
    assert CONFIG.textes["alerte_titre"] in message["content"]
    assert f"<@{JOUEUR}>" in message["content"]  # compte réel : un surnom se change
    assert str(JOUEUR) in journal(faux)[-1] and "lerte" in journal(faux)[-1]
    mentions = message["allowed_mentions"]
    assert mentions["parse"] == [] and [int(r) for r in mentions["roles"]] == [attaque]
    assert not mentions.get("users")


def test_alerte_refusee_hors_de_l_alliance(faux):
    assert commander(faux, "alerte", VISITEUR, situation="x") == [CONFIG.textes["refus_acces"]]
    assert faux.messages[faux.salon("defense")] == []


def test_alerte_limitee_a_une_par_minute_et_par_membre(faux):
    async def scenario(bot):
        assert await faux.commander("alerte", JOUEUR, situation="1") == [CONFIG.textes["alerte_envoyee"]]
        (attente,) = await faux.commander("alerte", JOUEUR, situation="2", quand=59)
        assert "seconde" in attente
        assert await faux.commander("alerte", AUTRE, situation="3", quand=59) == [CONFIG.textes["alerte_envoyee"]]
        assert await faux.commander("alerte", JOUEUR, situation="4", quand=61) == [CONFIG.textes["alerte_envoyee"]]
    avec_bot(faux, scenario)
    assert len(faux.messages[faux.salon("defense")]) == 3


def test_alerte_la_plus_longue_tient_dans_un_message(faux):
    avec_bot(faux, lambda bot: asyncio.sleep(0))
    option = next(c for c in faux.commandes if c["name"] == "alerte")["options"][0]
    assert option["max_length"] == 1500
    config = dataclasses.replace(CONFIG, textes={**CONFIG.textes, "alerte_titre": "T" * 200})
    faux.membres[JOUEUR]["nick"] = "_" * 32
    assert commander(faux, "alerte", JOUEUR, config=config, situation="x" * 1500) == [
        CONFIG.textes["alerte_envoyee"]]


def test_un_salon_supprime_pendant_la_marche_donne_une_reponse_et_le_bot_continue(faux):
    async def scenario(bot):
        del faux.salons[faux.salon("defense")]
        (reponse,) = await faux.commander("alerte", JOUEUR, situation="x")
        assert "--installer" in reponse and "redémarrer" in reponse
        assert len(await faux.commander("invitation", ADJOINT)) == 1
    avec_bot(faux, scenario)


def test_un_journal_inaccessible_n_empeche_pas_la_commande(faux, caplog):
    async def scenario(bot):
        del faux.salons[faux.salon("journal")]
        (reponse,) = await faux.commander("membre", ADJOINT, VISITEUR)
        assert "Joueur" in reponse
    avec_bot(faux, scenario)
    assert "Journal" in caplog.text


def test_une_erreur_imprevue_est_signalee_sans_details(faux, caplog, monkeypatch):
    async def panne(*_, **__):
        raise RuntimeError("détail interne")
    monkeypatch.setattr("discord_alliance_kit.bot.creer_invitation", panne)
    (reponse,) = commander(faux, "invitation", ADJOINT)
    assert "détail" not in reponse and "RuntimeError" in caplog.text


def test_hors_service_tant_que_le_bot_n_est_pas_pret_ou_sur_un_autre_serveur(faux):
    async def scenario(bot):
        bot.en_service = False
        assert await faux.commander("invitation", CHEF) == [CONFIG.textes["hors_service"]]
    avec_bot(faux, scenario)


# --- arrivées et départs --------------------------------------------------------

async def arriver(faux, relais, ident, nom="arrivant", **autres):
    faux.ajouter_membre(ident, nom, **autres)
    relais._connection.parse_guild_member_add({"guild_id": str(SERVEUR), **faux.membres[ident]})
    await faux.calme()


def test_un_arrivant_recoit_le_role_candidat(faux):
    avec_bot(faux, lambda bot: arriver(faux, bot, 50))
    assert roles(faux, 50) == {"Nouveau"}
    assert "arrivant" in journal(faux)[-1]


def test_un_bot_arrivant_n_est_pas_candidat(faux):
    avec_bot(faux, lambda bot: arriver(faux, bot, 50, bot=True))
    assert roles(faux, 50) == set()


def test_un_arrivant_reparti_aussitot_est_note_sans_arret(faux):
    async def scenario(bot):
        faux.ajouter_membre(50, "presse")
        donnees = faux.membres.pop(50)
        bot._connection.parse_guild_member_add({"guild_id": str(SERVEUR), **donnees})
        await faux.calme()
        await arriver(faux, bot, 51)
    avec_bot(faux, scenario)
    assert any("presse" in ligne and "n'a pas reçu" in ligne for ligne in journal(faux))
    assert roles(faux, 51) == {"Nouveau"}


def test_un_depart_est_note_meme_pour_un_membre_inconnu_du_cache(faux):
    async def scenario(bot):
        bot._connection.parse_guild_member_remove({"guild_id": str(SERVEUR), "user": {
            "id": "77", "username": "ancien", "discriminator": "0", "avatar": None}})
        await faux.calme()
    avec_bot(faux, scenario)
    assert "Départ" in journal(faux)[-1] and "ancien" in journal(faux)[-1]


def test_un_pseudo_ne_met_pas_en_forme_le_journal(faux):
    avec_bot(faux, lambda bot: arriver(faux, bot, 50, nom="**gras**"))
    assert r"\*\*gras\*\*" in journal(faux)[-1]


def test_les_arrivees_pendant_l_arret_sont_rattrapees_au_demarrage_et_apres_reconnexion(faux):
    faux.ajouter_membre(50, "absent")
    faux.ajouter_membre(51, "robot", bot=True)
    faux.ajouter_membre(52, "administrateur", [faux.ajouter_role("Garde", 1, bits("administrator"))])

    async def scenario(bot):
        assert roles(faux, 50) == {"Nouveau"}
        assert roles(faux, 51) == set() and roles(faux, 52) == {"Garde"} and roles(faux, PROPRIETAIRE) == set()
        faux.ajouter_membre(53, "pendant la coupure")
        commandes, faux.commandes = faux.commandes, None
        lignes = len(journal(faux))
        await asyncio.gather(bot.on_ready(), bot.on_ready())
        assert roles(faux, 53) == {"Nouveau"}
        assert commandes and faux.commandes is None  # les commandes ne sont pas renvoyées
        assert len(journal(faux)) == lignes + 1
    avec_bot(faux, scenario)
    assert roles(faux, JOUEUR) == {"Joueur"}


def test_un_membre_protege_n_arrete_pas_le_rattrapage(faux):
    faux.ajouter_membre(50, "haut", [faux.ajouter_role("Garde", 9)])
    faux.ajouter_membre(51, "simple")
    avec_bot(faux, lambda bot: asyncio.sleep(0))
    assert roles(faux, 51) == {"Nouveau"}


def test_le_rattrapage_tient_en_une_ligne_de_journal(faux):
    for i in range(30):
        faux.ajouter_membre(100 + i, f"membre{i}")
    avec_bot(faux, lambda bot: asyncio.sleep(0))
    assert len(journal(faux)) == 2 and "30" in journal(faux)[0]


def test_aucune_mention_dans_le_journal(faux):
    avec_bot(faux, lambda bot: arriver(faux, bot, 50, nom="@everyone"))
    for message in faux.messages[faux.salon("journal")]:
        assert message["allowed_mentions"] == {"parse": []}


# --- droits au démarrage ----------------------------------------------------------

def test_les_droits_permanents_suffisent(faux):
    async def scenario(bot):
        assert controler_droits(bot.structure, CONFIG) == []
    avec_bot(faux, scenario)


@pytest.mark.parametrize(("preparer", "attendu"), [
    (lambda f: f.salons[f.salon("defense")].update(permission_overwrites=[
        o for o in f.salons[f.salon("defense")]["permission_overwrites"] if o["id"] != str(ROLE_BOT)]
        + [{"id": str(ROLE_BOT), "type": 0, "allow": str(bits("view_channel", "send_messages")), "deny": "0"}]),
     "defense"),
    (lambda f: f.roles[ROLE_BOT].update(permissions=str(PERMANENT & ~bits("manage_roles"))), "Gérer les rôles"),
    (lambda f: f.roles[ROLE_BOT].update(position=1) or f.roles[f.role("Nouveau")].update(position=5), "Nouveau"),
])
def test_un_droit_perdu_est_signale_au_demarrage(faux, preparer, attendu):
    preparer(faux)

    async def scenario():
        serveur = await faux.connecter(Relais(CONFIG, SERVEUR))
        return controler_droits(await lire_structure(serveur, CONFIG), CONFIG)
    assert any(attendu in a for a in asyncio.run(scenario()))


def test_seules_les_intentions_necessaires_sont_demandees():
    intentions = Relais(CONFIG, SERVEUR).intents
    assert {nom for nom, actif in intentions if actif} == {"guilds", "members"}
    assert {nom for nom, actif in Relais(CONFIG, SERVEUR, permanent=False).intents if actif} == {"guilds"}


# --- courses et pannes --------------------------------------------------------------

def test_specialite_ne_rend_pas_un_role_retire_entre_temps(faux):
    async def retirer():
        faux.membres[JOUEUR]["roles"] = []

    async def scenario(bot):
        faux.avant = {("PUT", "/roles/"): retirer}
        await faux.commander("specialite", JOUEUR, profil="attaque")
    avec_bot(faux, scenario)
    assert "Joueur" not in roles(faux, JOUEUR)


def test_specialite_relit_le_membre_avant_d_agir(faux):
    async def retirer():
        faux.membres[JOUEUR]["roles"] = []

    async def scenario(bot):
        faux.avant = {("GET", "/members/13"): retirer}
        assert await faux.commander("specialite", JOUEUR, profil="attaque") == [CONFIG.textes["refus_acces"]]
    avec_bot(faux, scenario)
    assert roles(faux, JOUEUR) == set()


def test_specialite_est_limitee(faux):
    async def scenario(bot):
        await faux.commander("specialite", JOUEUR, profil="attaque")
        (reponse,) = await faux.commander("specialite", JOUEUR, profil="economie", quand=1)
        assert "seconde" in reponse
    avec_bot(faux, scenario)


def test_une_promotion_entre_temps_protege_le_joueur(faux):
    async def promouvoir():
        faux.membres[JOUEUR]["roles"] = [str(faux.role("Adjoint"))]

    async def scenario(bot):
        faux.avant = {("GET", "/members/13"): promouvoir}
        assert await faux.commander("candidat", CHEF, JOUEUR) == [PROTEGE]
    avec_bot(faux, scenario)
    assert roles(faux, JOUEUR) == {"Adjoint"}


def test_un_membre_accepte_pendant_le_rattrapage_ne_redevient_pas_candidat(faux):
    faux.ajouter_membre(50, "accepte")

    async def accepter():
        faux.membres[50]["roles"] = [str(faux.role("Joueur"))]
    faux.avant = {("GET", "/members/50"): accepter}
    avec_bot(faux, lambda bot: asyncio.sleep(0))
    assert roles(faux, 50) == {"Joueur"}


async def _couper():
    raise aiohttp.ClientConnectionError


def test_une_coupure_pendant_l_ecriture_du_journal_ne_fait_pas_mentir_la_commande(faux):
    async def scenario(bot):
        faux.avant = {("POST", "/messages"): _couper}
        (reponse,) = await faux.commander("membre", ADJOINT, VISITEUR)
        assert "Joueur" in reponse
    avec_bot(faux, scenario)


def test_une_arrivee_pendant_une_coupure_est_notee_et_rattrapee_a_la_reprise(faux):
    async def scenario(bot):
        faux.avant = {("PUT", "/roles/"): _couper}
        await arriver(faux, bot, 50)
        assert "n'a pas reçu" in journal(faux)[-1] and roles(faux, 50) == set()
        await bot.on_resumed()
        assert roles(faux, 50) == {"Nouveau"}
    avec_bot(faux, scenario)


def test_le_bot_signale_son_retrait_du_serveur(faux):
    async def scenario(bot):
        assert not bot.retire.is_set()
        bot._connection.parse_guild_delete({"id": str(SERVEUR)})
        await faux.calme()
        assert bot.retire.is_set()
        await bot.on_ready()  # ne plante pas sans serveur
    avec_bot(faux, scenario)


def test_une_session_d_installation_ne_repond_pas_aux_commandes(faux):
    """Elle partage le token du bot permanent, qui doit seul répondre."""
    async def scenario():
        await faux.connecter(Relais(CONFIG, SERVEUR, permanent=False))
        return await faux.commander("alerte", JOUEUR, situation="x")
    assert asyncio.run(scenario()) == []


def test_le_bot_peut_rester_sous_le_staff(faux):
    """Conseil de la page Sécurité : un token volé ne permet alors pas de se donner un rôle du staff."""
    ordre = ["Nouveau", "Visiteur", "Joueur", "Équipe économie", "Équipe attaque", "Kit", "Adjoint", "Chef"]
    for position, nom in enumerate(ordre, 1):
        faux.roles[faux.role(nom)]["position"] = position

    async def scenario(bot):
        assert controler_droits(bot.structure, CONFIG) == []
        assert "Joueur" in (await faux.commander("membre", ADJOINT, VISITEUR))[0]
        assert "discord.gg" in (await faux.commander("invitation", ADJOINT))[0]
        assert await faux.commander("alerte", JOUEUR, situation="x") == [CONFIG.textes["alerte_envoyee"]]
    avec_bot(faux, scenario)
