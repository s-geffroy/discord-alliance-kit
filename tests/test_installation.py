import asyncio
import copy
import datetime
import dataclasses

import discord
import pytest

from conftest import EXEMPLE
from discord_alliance_kit.configuration import TOUS, charger
from discord_alliance_kit.installation import ErreurInstallation, Options, controler, installer
from discord_alliance_kit.permissions import (
    DROITS_RETIRES_A_TOUS, NOMS_DISCORD, acces_bot_categorie, acces_bot_salon, droits_bot, droits_categorie,
    droits_role, droits_salon)
from discord_alliance_kit.plan import rendre_guide
from faux_discord import ADMIN, EVERYONE, PROPRIETAIRE, ROLE_BOT, SERVEUR, Coupure, FauxDiscord, bits

CONFIG = charger(EXEMPLE)
MINIMUM = bits(*droits_bot(CONFIG).installation)
TEXTE, VOCAL, CATEGORIE = 0, 2, 4


def lancer(faux, config=CONFIG, options=Options(), pause=None):
    """Une connexion neuve, comme à chaque lancement de la commande. Rend le texte affiché."""
    sortie = []

    async def deroulement():
        serveur = await faux.connecter(discord.Client(intents=discord.Intents.default()))
        controle = await controler(serveur, config, options)
        sortie.extend(controle.avertissements)
        avant = len(faux.ecritures)
        assert avant == deroulement.avant, "le contrôle ne doit rien écrire"
        await installer(controle, sortie.append, pause)
    deroulement.avant = len(faux.ecritures)
    asyncio.run(deroulement())
    return "\n".join(sortie)


def refus(faux, attendu, config=CONFIG, options=Options()):
    """L'installation est refusée avant toute écriture."""
    avant = len(faux.ecritures)
    with pytest.raises(ErreurInstallation) as info:
        lancer(faux, config, options)
    assert attendu in str(info.value), str(info.value)
    assert len(faux.ecritures) == avant
    return str(info.value)


def acces(faux, salon):
    return {int(o["id"]): (int(o["allow"]), int(o["deny"])) for o in salon["permission_overwrites"]
            if int(o["allow"]) or int(o["deny"])}


def etat(faux):
    """Tout ce que l'installation règle, sans les identifiants."""
    noms = {int(r["id"]): r["name"] for r in faux.roles.values()}
    salons = {int(s["id"]): s for s in faux.salons.values()}
    return {
        "serveur": (faux.serveur["name"], faux.serveur["verification_level"]),
        "roles": [(r["name"], int(r["permissions"]), r["color"], r["hoist"], r["mentionable"])
                  for r in sorted(faux.roles.values(), key=lambda r: (r["position"], -int(r["id"])))],
        "salons": sorted(
            (s["name"], s["type"], s["topic"] or "", s["parent_id"] and salons[int(s["parent_id"])]["name"] or "",
             sorted((noms[r], a, d) for r, (a, d) in acces(faux, s).items())) for s in salons.values()),
        "messages": {salons[i]["name"]: [(m["content"], m["pinned"]) for m in messages]
                     for i, messages in faux.messages.items()},
        "invitations": len(faux.invitations),
    }


def paire(droits):
    return (bits(*(n for n, v in droits.items() if v)), bits(*(n for n, v in droits.items() if not v)))


@pytest.mark.parametrize("droits", [ADMIN, MINIMUM], ids=["administrateur", "droits minimaux"])
def test_un_serveur_vide_recoit_exactement_la_structure_calculee(droits):
    faux = FauxDiscord(droits)
    lancer(faux)
    e = etat(faux)
    assert e["serveur"] == (CONFIG.nom_serveur, 2)
    retires = bits(*DROITS_RETIRES_A_TOUS)
    separes = (CONFIG.fonctions.membre, *CONFIG.fonctions.staff)
    assert e["roles"] == [
        ("@everyone", EVERYONE & ~retires, 0, False, False),
        *((r.nom, bits(*droits_role(CONFIG, r.cle, droits == ADMIN)), r.couleur, r.cle in separes, False)
          for r in CONFIG.roles),
        ("Kit", droits, 0, False, False)]
    noms = {r.cle: r.nom for r in CONFIG.roles} | {TOUS: "@everyone"}

    def regles(droits_kit, bot):
        return sorted([(noms[c], *paire(d)) for c, d in droits_kit.items()] + [("Kit", *paire(bot))])
    attendus = []
    for c in CONFIG.categories:
        attendus.append((c.nom, CATEGORIE, "", "", regles(droits_categorie(CONFIG, c), acces_bot_categorie(c))))
        attendus += [(s.nom, VOCAL if s.vocal else TEXTE, s.sujet or "", c.nom,
                      regles(droits_salon(CONFIG, s), acces_bot_salon(CONFIG, s))) for s in c.salons]
    assert e["salons"] == sorted(attendus)
    for c in CONFIG.categories:
        for s in c.salons:
            guide = rendre_guide(CONFIG, s)
            assert e["messages"][s.nom] == ([(guide, True)] if guide else [])


def test_l_invitation_est_individuelle_et_affichee():
    faux = FauxDiscord(MINIMUM)
    sortie = lancer(faux)
    (invitation,) = faux.invitations
    assert (invitation["max_age"], invitation["max_uses"]) == (86400, 1)
    assert int(invitation["channel"]["id"]) == faux.salon("regles")
    assert f"https://discord.gg/{invitation['code']}" in sortie


@pytest.mark.parametrize("droits", [ADMIN, MINIMUM], ids=["administrateur", "droits minimaux"])
def test_une_relance_n_ecrit_rien(droits):
    faux = FauxDiscord(droits)
    lancer(faux)
    avant, faux.ecritures = etat(faux), []
    lancer(faux)
    assert faux.ecritures == []
    assert etat(faux) == avant


@pytest.mark.parametrize("droits", [ADMIN, MINIMUM], ids=["administrateur", "droits minimaux"])
def test_une_installation_coupee_a_n_importe_quel_moment_se_relance(droits):
    temoin = FauxDiscord(droits)
    lancer(temoin)
    attendu, total = etat(temoin), len(temoin.ecritures)
    assert total > 25
    for coupure in range(1, total + 1):
        faux = FauxDiscord(droits)
        faux.panne_apres = coupure
        with pytest.raises(Coupure):
            lancer(faux)
        assert len(faux.ecritures) == coupure
        faux.panne_apres = None
        lancer(faux)
        assert etat(faux) == attendu, f"coupure après l'écriture {coupure}"


@pytest.mark.parametrize("manquant", sorted(droits_bot(CONFIG).installation))
def test_un_droit_manquant_est_nomme_avant_toute_ecriture(manquant):
    # Le même droit accordé à @everyone ne compte pas : l'installation le lui retire ou peut le lui retirer.
    refus(FauxDiscord(MINIMUM & ~bits(manquant)), NOMS_DISCORD[manquant])


def test_les_webhooks_demandent_leur_droit_et_sont_retrouves():
    refus(FauxDiscord(MINIMUM), "Gérer les webhooks", options=Options(webhooks=True))
    faux = FauxDiscord(MINIMUM | bits("manage_webhooks"))
    assert "webhook" not in lancer(faux).lower()
    for _ in range(2):
        sortie = lancer(faux, options=Options(webhooks=True))
        (webhook,) = faux.webhooks
        assert int(webhook["channel_id"]) == faux.salon("reperage")
        assert "https://discord.com/api/webhooks/" in sortie and "secret0" in sortie


def test_un_bot_sans_role_propre_est_refuse():
    faux = FauxDiscord()
    faux.roles[ROLE_BOT]["tags"] = {}
    refus(faux, "--lien-bot")


# --- serveur déjà utilisé ---------------------------------------------------

def test_les_elements_etrangers_au_kit_sont_intacts():
    faux = FauxDiscord(MINIMUM)
    faux.ajouter_role("Musique", 1, bits("priority_speaker"), color=5)
    ami = faux.ajouter_role("Ami", 1)
    categorie = faux.ajouter_salon("Vieux salons", CATEGORIE)
    salon = faux.ajouter_salon("blabla", TEXTE, categorie, {ami: (bits("view_channel"), 0)})
    faux.ajouter_message(salon, PROPRIETAIRE, "bonjour [EXM:guide:regles]")
    faux.ajouter_membre(1, "ancien", [ami])
    invitation = dict(faux.ajouter_invitation(salon, PROPRIETAIRE, 0, 0))
    gardes = copy.deepcopy((faux.salons, faux.messages, faux.membres))
    sortie = lancer(faux)
    for avant, apres in zip(gardes, (faux.salons, faux.messages, faux.membres)):
        assert {k: apres[k] for k in avant} == avant
    assert faux.invitations[0] == invitation
    assert "sans limite" in sortie  # invitation permanente signalée, jamais révoquée
    assert faux.roles[ami]["position"] < faux.roles[faux.role("Musique")]["position"]
    assert int(faux.roles[faux.role("Musique")]["permissions"]) == bits("priority_speaker")
    assert not [e for e in faux.ecritures if e[0] == "DELETE"]


def test_un_niveau_de_verification_plus_strict_est_conserve():
    faux = FauxDiscord()
    faux.serveur["verification_level"] = 4
    lancer(faux)
    assert faux.serveur["verification_level"] == 4


@pytest.mark.parametrize("preparer", [
    lambda f: [f.ajouter_role("Joueur"), f.ajouter_role("Joueur")],
    lambda f: [f.ajouter_salon("Gestion", CATEGORIE), f.ajouter_salon("Gestion", CATEGORIE)],
    lambda f: [f.ajouter_salon("conseil", TEXTE, c) for c in [f.ajouter_salon("Gestion", CATEGORIE)] * 2],
], ids=["rôle", "catégorie", "salon"])
def test_un_doublon_arrete_tout(preparer):
    faux = FauxDiscord()
    preparer(faux)
    refus(faux, "en double")


def test_un_role_place_au_dessus_du_bot_arrete_tout():
    faux = FauxDiscord()
    faux.ajouter_role("Chef", 2)
    message = refus(faux, "« Chef »")
    assert "« Kit »" in message and "au-dessus" in message


def test_un_role_gere_par_une_autre_application_arrete_tout():
    faux = FauxDiscord()
    faux.ajouter_role("Chef", 1, managed=True)
    refus(faux, "« Chef »")


def test_les_roles_existants_sont_remis_dans_l_ordre_sans_deranger_les_autres():
    faux = FauxDiscord(MINIMUM)
    for nom in ("Nouveau", "Chef", "Avant", "Joueur", "Apres"):  # chacun est ajouté tout en bas
        faux.ajouter_role(nom)
    lancer(faux)
    ordre = [r[0] for r in etat(faux)["roles"]]
    assert [n for n in ordre if n in {r.nom for r in CONFIG.roles}] == [r.nom for r in CONFIG.roles]
    assert ordre.index("Apres") < ordre.index("Avant") and ordre[-1] == "Kit"


def test_un_salon_invisible_arrete_tout_s_il_reste_quelque_chose_a_creer():
    faux = FauxDiscord(MINIMUM)
    faux.ajouter_salon("journal", TEXTE, None, {SERVEUR: (0, bits("view_channel"))})
    assert "1 salon" in refus(faux, "invisible")


def test_un_salon_invisible_est_seulement_signale_si_tout_existe_deja():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    faux.ajouter_salon("secret", TEXTE, None, {SERVEUR: (0, bits("view_channel"))})
    assert "invisible" in lancer(faux)


def test_un_salon_du_kit_dont_le_bot_a_perdu_l_acces_arrete_tout():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    journal = faux.salons[faux.salon("journal")]
    journal["permission_overwrites"] = [o for o in journal["permission_overwrites"] if o["id"] != str(ROLE_BOT)]
    refus(faux, "invisible")


def test_les_acces_modifies_a_la_main_sont_signales_puis_retablis():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    avant = etat(faux)
    ami = faux.ajouter_role("Ami")
    salon = faux.salons[faux.salon("conseil")]
    salon["permission_overwrites"] = [*salon["permission_overwrites"],
                                      {"id": str(ami), "type": 0, "allow": str(bits("view_channel")), "deny": "0"}]
    sortie = lancer(faux)
    assert "conseil" in sortie and "accès" in sortie
    assert etat(faux)["salons"] == avant["salons"]


def test_un_salon_ajoute_a_la_main_dans_une_categorie_conforme_n_est_pas_touche():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    gestion = faux.salon("Gestion")
    ajoute = faux.ajouter_salon("notes", TEXTE, gestion)
    faux.salons[ajoute]["permission_overwrites"] = list(faux.salons[gestion]["permission_overwrites"])
    avant, faux.ecritures = copy.deepcopy(faux.salons[ajoute]), []
    lancer(faux)
    assert faux.salons[ajoute] == avant and faux.ecritures == []


def test_changer_une_categorie_signale_les_salons_synchronises():
    faux = FauxDiscord(MINIMUM)
    faux.ajouter_salon("notes", TEXTE, faux.ajouter_salon("Gestion", CATEGORIE))
    assert "notes" in lancer(faux)


def test_un_salon_du_meme_nom_ailleurs_est_signale_et_garde():
    faux = FauxDiscord(MINIMUM)
    ancien = faux.ajouter_salon("discussion")
    avant = copy.deepcopy(faux.salons[ancien])
    assert "discussion" in lancer(faux)
    assert faux.salons[ancien] == avant


def test_administrator_coche_par_le_proprietaire_sur_la_direction_est_conserve():
    faux = FauxDiscord(MINIMUM)
    assert "Administrateur" in lancer(faux)  # rappel : le bot ne peut pas cocher la case
    chef = faux.role("Chef")
    faux.roles[chef]["permissions"] = str(ADMIN)
    faux.ecritures = []
    assert "Administrateur" not in lancer(faux)
    assert int(faux.roles[chef]["permissions"]) == ADMIN and faux.ecritures == []


# --- guides -----------------------------------------------------------------

def avec_guide(texte):
    accueil = CONFIG.categories[0]
    salon = dataclasses.replace(accueil.salons[0], guide=texte)
    return dataclasses.replace(CONFIG, categories=(
        dataclasses.replace(accueil, salons=(salon, *accueil.salons[1:])), *CONFIG.categories[1:]))


def test_un_guide_change_est_modifie_sur_place():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    lancer(faux, avec_guide("Nouveau texte"))
    (message,) = faux.messages[faux.salon("regles")]
    assert message["content"].startswith("Nouveau texte") and message["pinned"]


def test_un_guide_desepingle_est_retrouve_parmi_les_messages():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    regles = faux.salon("regles")
    faux.epingles[regles].clear()
    faux.messages[regles][0]["pinned"] = False
    for i in range(150):
        faux.ajouter_message(regles, PROPRIETAIRE, f"message {i} [EXM:guide:regles]")
    lancer(faux)
    assert faux.epingles[regles] == [int(faux.messages[regles][0]["id"])]
    assert len(faux.messages[regles]) == 151


def test_trop_d_epingles_est_signale_sans_arreter_l_installation():
    faux = FauxDiscord(MINIMUM)
    accueil = faux.ajouter_salon("Accueil", CATEGORIE)
    regles = faux.ajouter_salon("regles", TEXTE, accueil)
    for i in range(250):
        faux.epingles[regles].append(int(faux.ajouter_message(regles, PROPRIETAIRE, f"m{i}")["id"]))
    assert "épingl" in lancer(faux)
    assert len(faux.invitations) == 1


def test_des_droits_inattendus_apres_ecriture_arretent_avant_les_guides(monkeypatch):
    faux = FauxDiscord(MINIMUM)
    creer = FauxDiscord.creer_salon

    def infidele(self, serveur, corps):
        salon = creer(self, serveur, corps)
        if corps["name"] == "conseil":
            self.salons[int(salon["id"])]["permission_overwrites"] = [
                o for o in corps["permission_overwrites"] if o["id"] != str(SERVEUR)]
        return salon
    import faux_discord
    monkeypatch.setattr(faux_discord, "_ROUTES", [
        (m, r, infidele if f is creer else f) for m, r, f in faux_discord._ROUTES])
    with pytest.raises(ErreurInstallation, match="conseil"):
        lancer(faux)
    assert not any(faux.messages.values()) and not faux.invitations


@pytest.mark.parametrize(("preparer", "attendu"), [
    (lambda f: [f.ajouter_role(f"r{i}") for i in range(245)], "250 rôles"),
    (lambda f: [f.ajouter_salon(f"s{i}") for i in range(490)], "500 salons"),
    (lambda f: [f.ajouter_salon(f"s{i}", TEXTE, c) for c in [f.ajouter_salon("Alliance", CATEGORIE)]
                for i in range(48)], "50 salons"),
])
def test_les_limites_de_discord_sont_controlees_avant(preparer, attendu):
    faux = FauxDiscord()
    preparer(faux)
    refus(faux, attendu)


def test_l_icone_est_envoyee():
    faux = FauxDiscord(MINIMUM)
    lancer(faux, options=Options(icone=b"\x89PNG\r\n\x1a\n" + b"0" * 20))
    assert faux.serveur["icon"].startswith("data:image/png;base64,")


def test_les_roles_crees_sont_deja_dans_l_ordre():
    # Déplacer des rôles est l'opération la plus fragile sur un serveur neuf : le rôle du bot y est tout en bas.
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    assert not [e for e in faux.ecritures if e[0] == "PATCH" and e[1].endswith("/roles")]


def test_un_marqueur_recopie_par_un_membre_n_est_pas_pris_pour_le_guide():
    faux = FauxDiscord(MINIMUM)
    regles = faux.ajouter_salon("regles", TEXTE, faux.ajouter_salon("Accueil", CATEGORIE))
    copie = rendre_guide(CONFIG, CONFIG.categories[0].salons[0])
    faux.epingles[regles].append(int(faux.ajouter_message(regles, PROPRIETAIRE, copie)["id"]))
    lancer(faux)
    assert len(faux.messages[regles]) == 2 and len(faux.epingles[regles]) == 2


@pytest.mark.parametrize("changement", [
    {"uses": 1}, {"max_uses": 0}, {"max_age": 0}, {"expires_at": "2026-01-02T00:00:00+00:00"},
    {"expires_at": (discord.utils.utcnow() + datetime.timedelta(hours=2)).isoformat()},
    {"inviter": {"id": str(PROPRIETAIRE), "username": "x", "discriminator": "0", "avatar": None}},
], ids=["utilisée", "illimitée", "permanente", "expirée", "bientôt expirée", "d'un autre"])
def test_seule_une_invitation_valable_du_bot_est_reprise(changement):
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    faux.invitations[0].update(changement)
    lancer(faux)
    assert len(faux.invitations) == 2


# --- adoption d'un serveur existant ---------------------------------------------------

def test_les_droits_remplaces_sur_un_role_existant_sont_annonces():
    faux = FauxDiscord()
    faux.ajouter_role("Adjoint", 1, bits("ban_members", "kick_members"))
    sortie = lancer(faux)
    ligne = next(x for x in sortie.splitlines() if "Adjoint" in x)
    assert "Bannir des membres" in ligne and "Gérer les messages" in ligne and "Expulser" not in ligne


@pytest.mark.parametrize("nom", ["Chef", "Adjoint", "Joueur"])
def test_les_porteurs_d_un_role_existant_sont_annonces_comme_internes(nom):
    faux = FauxDiscord()
    faux.ajouter_role(nom)
    assert any(f"« {nom} »" in x and "porteurs" in x for x in lancer(faux).splitlines())
    assert "porteurs" not in lancer(faux)  # seulement à l'adoption


def test_les_membres_actuels_sont_prevenus_qu_ils_deviendront_candidats():
    faux = FauxDiscord()
    for i in range(5):
        faux.ajouter_membre(i + 1, f"m{i}")
    assert "« Nouveau »" in lancer(faux)
    assert "« Nouveau »" not in lancer(faux)


def test_un_role_administrateur_que_le_bot_ne_peut_pas_regler_arrete_tout():
    faux = FauxDiscord(MINIMUM)
    faux.ajouter_role("Adjoint", 1, ADMIN)
    refus(faux, "« Adjoint »")


@pytest.mark.parametrize(("nom", "type_"), [("Salon vocal", VOCAL), ("Vocal", CATEGORIE)])
def test_un_salon_que_le_bot_voit_sans_pouvoir_le_gerer_arrete_tout(nom, type_):
    faux = FauxDiscord(MINIMUM)
    ferme = {SERVEUR: (0, bits("connect") if type_ == VOCAL else bits("manage_channels")),
             **({ROLE_BOT: (0, bits("manage_channels"))} if type_ == CATEGORIE else {})}
    parent = None if type_ == CATEGORIE else faux.ajouter_salon("Vocal", CATEGORIE)
    faux.ajouter_salon(nom, type_, parent, ferme)
    assert "Gérer" in refus(faux, f"« {nom} »")


def test_un_nom_reecrit_par_discord_arrete_sans_multiplier_les_copies():
    faux = FauxDiscord()
    faux.reecrire_nom = lambda nom: nom.replace("Salon vocal", "Salon-vocal")
    with pytest.raises(ErreurInstallation, match="Salon-vocal"):
        lancer(faux)


def test_un_salon_synchronise_suit_sa_categorie_sans_fausse_alerte():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    gestion, conseil = faux.salon("Gestion"), faux.salon("conseil")
    ancien = [o for o in faux.salons[gestion]["permission_overwrites"]
              if o["id"] != str(faux.role("Adjoint"))]
    faux.salons[gestion]["permission_overwrites"] = ancien
    faux.salons[conseil]["permission_overwrites"] = ancien
    lancer(faux)
    # Le salon « conseil » veut d'autres accès que sa catégorie, qui vient de les écraser.
    vocal, interne = faux.salon("Vocal"), faux.salon("Salon vocal")
    faux.salons[vocal]["permission_overwrites"] = faux.salons[interne]["permission_overwrites"]
    lancer(faux)


def test_changer_le_tag_modifie_les_guides_sur_place():
    faux = FauxDiscord(MINIMUM)
    lancer(faux)
    lancer(faux, dataclasses.replace(CONFIG, tag="NEW"))
    (message,) = faux.messages[faux.salon("regles")]
    assert message["content"].endswith("[NEW:guide:regles]")


def test_le_droit_webhook_manquant_donne_la_bonne_commande():
    refus(FauxDiscord(MINIMUM), "--lien-bot avec --webhooks", options=Options(webhooks=True))


# --- pause pour donner les rôles dans Discord --------------------------------------------

def test_la_pause_vient_apres_les_roles_et_avant_les_salons():
    faux, pauses = FauxDiscord(MINIMUM), []

    async def pause():
        pauses.append(([r.nom for r in CONFIG.roles if r.nom in {x["name"] for x in faux.roles.values()}],
                       len(faux.salons)))
    lancer(faux, pause=pause)
    assert pauses == [([r.nom for r in CONFIG.roles], 0)]
    lancer(faux, pause=pause)
    assert len(pauses) == 1  # rien de nouveau à donner


def test_une_installation_coupee_pendant_la_pause_la_propose_de_nouveau():
    faux, pauses = FauxDiscord(MINIMUM), []

    async def couper():
        raise Coupure

    async def pause():
        pauses.append(1)
    with pytest.raises(Coupure):
        lancer(faux, pause=couper)
    lancer(faux, pause=pause)
    assert pauses == [1]


def test_un_role_supprime_pendant_la_pause_arrete_avant_les_salons():
    faux = FauxDiscord(MINIMUM)

    async def pause():
        del faux.roles[faux.role("Joueur")]
    with pytest.raises(ErreurInstallation, match="Joueur"):
        lancer(faux, pause=pause)
    assert faux.salons == {}
