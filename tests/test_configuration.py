import copy

import pytest
import yaml

from conftest import EXEMPLE
from discord_alliance_kit.configuration import ErreurConfiguration, _Validation, analyser, charger


def erreurs(texte):
    with pytest.raises(ErreurConfiguration) as info:
        analyser(texte)
    return info.value.erreurs


def erreurs_apres(donnees, modifier):
    modifier(donnees)
    return erreurs(yaml.safe_dump(donnees, allow_unicode=True))


def salon(donnees, nom):
    return next(s for c in donnees["categories"] for s in c["salons"] if s["nom"] == nom)


# --- Configuration valide ---------------------------------------------------

def test_l_exemple_neutre_est_lu_en_entier():
    config = charger(EXEMPLE)
    assert config.nom_serveur == "[EXM] Alliance Exemple"
    assert (config.univers, config.langue, config.fuseau) == ("s999-xx", "fr", "Europe/Paris")
    assert [r.cle for r in config.roles] == [
        "nouveau", "visiteur", "joueur", "economie", "attaque", "adjoint", "chef"]
    assert config.roles[2].couleur == 0x3498DB
    assert config.fonctions.staff == ("adjoint", "chef")
    assert config.fonctions.interne == ("joueur", "adjoint", "chef")
    assert config.bot.salon_journal == "journal"
    assert config.modules["classement"] == {"actif": True, "salon": "annonces", "heure": "08:00"}


def test_les_acces_sont_developpes_en_cles_de_roles():
    config = charger(EXEMPLE)
    acces = {s.nom: s.roles_acces for c in config.categories for s in c.salons}
    assert acces["regles"] == ("everyone",)
    assert acces["candidatures"] == ("nouveau", "adjoint", "chef")
    assert acces["diplomatie"] == ("visiteur", "adjoint", "chef")
    assert acces["conseil"] == ("adjoint", "chef")
    assert acces["discussion"] == ("joueur", "adjoint", "chef")


def test_un_acces_ecrit_dans_le_desordre_suit_l_ordre_des_rangs(donnees):
    salon(donnees, "candidatures")["acces"] = ["staff", "candidat", "staff"]
    config = analyser(yaml.safe_dump(donnees))
    assert config.categories[0].salons[1].roles_acces == ("nouveau", "adjoint", "chef")


def test_les_textes_absents_gardent_leur_valeur_par_defaut(donnees):
    config = analyser(yaml.safe_dump(donnees))
    assert config.textes["alerte_titre"] == "ALERTE"
    assert config.textes["refus_acces"] == "Accréditation insuffisante."


def test_les_sections_facultatives_peuvent_manquer(donnees):
    del donnees["textes"], donnees["modules"], donnees["bot"]["salons_webhooks"]
    config = analyser(yaml.safe_dump(donnees))
    assert config.modules == {} and config.bot.salons_webhooks == ()


def test_un_module_inactif_n_exige_pas_ses_reglages(donnees):
    donnees["modules"]["classement"] = {"actif": False}
    assert analyser(yaml.safe_dump(donnees)).modules["classement"] == {"actif": False}


# --- Une règle, un refus ----------------------------------------------------

REFUS = {
    "cle inconnue": (lambda d: d.update(aliance=1), "aliance : clé inconnue"),
    "section absente": (lambda d: d.pop("roles"), "roles : champ obligatoire"),
    "section du mauvais type": (lambda d: d.update(alliance="EXM"), "alliance : "),
    "tag vide": (lambda d: d["alliance"].update(tag=" "), "alliance.tag : "),
    "tag avec crochets": (lambda d: d["alliance"].update(tag="[EXM]"), "alliance.tag : "),
    "tag lu comme un booleen": (lambda d: d["alliance"].update(tag=False), "entre guillemets"),
    "nom de serveur trop long": (lambda d: d["alliance"].update(nom="a" * 95), "100 caractères"),
    "univers": (lambda d: d.update(univers="999"), "univers : "),
    "langue": (lambda d: d.update(langue="en"), "langue : "),
    "fuseau": (lambda d: d.update(fuseau="Europe/Atlantide"), "fuseau : "),
    "fuseau chemin": (lambda d: d.update(fuseau="../etc/passwd"), "fuseau : "),
    "couleur": (lambda d: d["roles"][2].update(couleur="bleu"), "roles[2].couleur : "),
    "cle de role reservee": (lambda d: d["roles"][0].update(cle="everyone"), "réservé"),
    "cle de role en double": (lambda d: d["roles"][1].update(cle="nouveau"), "roles[1].cle : "),
    "nom de role en double": (lambda d: d["roles"][1].update(nom="Nouveau"), "roles[1].nom : "),
    "nom de role trop long": (lambda d: d["roles"][1].update(nom="a" * 101), "roles[1].nom : "),
    "fonction absente": (lambda d: d["fonctions"].pop("conseil"), "fonctions.conseil : champ obligatoire"),
    "fonction vers role inconnu": (lambda d: d["fonctions"].update(alerte="zzz"), "fonctions.alerte : "),
    "fonction partagee": (lambda d: d["fonctions"].update(invite="nouveau"), "fonctions.invite : "),
    "rangs inverses": (lambda d: d["fonctions"].update(conseil="chef", direction="adjoint"), "rang"),
    "specialite avec acces": (lambda d: d["fonctions"].update(specialites=["joueur"]), "fonctions.specialites[0] : "),
    "specialite au-dessus du conseil": (
        lambda d: d["roles"].append(d["roles"].pop(3)), "fonctions.specialites[0] : "),
    "type de salon": (lambda d: salon(d, "regles").update(type="forum"), "categories[0].salons[0].type : "),
    "acces inconnu": (lambda d: salon(d, "regles").update(acces=["amis"]), "categories[0].salons[0].acces : "),
    "acces par specialite": (lambda d: salon(d, "regles").update(acces=["attaque"]), "salons[0].acces : "),
    "acces vide": (lambda d: salon(d, "regles").update(acces=[]), "salons[0].acces : "),
    "salon ferme au staff": (lambda d: salon(d, "candidatures").update(acces=["candidat"]), "staff"),
    "salon en double": (lambda d: salon(d, "conseil").update(nom="regles"), "categories[1].salons[0].nom : "),
    "categorie en double": (lambda d: d["categories"][1].update(nom="Accueil"), "categories[1].nom : "),
    "nom de salon transforme par Discord": (lambda d: salon(d, "regles").update(nom="Mes Règles"), "« mes-règles »"),
    "sujet trop long": (lambda d: salon(d, "regles").update(sujet="a" * 1025), "1024 caractères"),
    "guide trop long": (lambda d: salon(d, "regles").update(guide="a" * 1990), "2000 caractères"),
    "guide vide": (lambda d: salon(d, "regles").update(guide=""), "salons[0].guide : "),
    "guide vocal": (lambda d: salon(d, "Salon vocal").update(guide="x"), "salons[0].guide : "),
    "sujet vocal": (lambda d: salon(d, "Salon vocal").update(sujet="x"), "salons[0].sujet : "),
    "lecture seule non booleenne": (lambda d: salon(d, "regles").update(lecture_seule="oui"), "true ou false"),
    "trop de salons": (
        lambda d: d["categories"][1]["salons"].extend(
            {"nom": f"s{i}", "type": "texte", "acces": ["staff"]} for i in range(49)),
        "50 salons"),
    "journal hors staff": (lambda d: d["bot"].update(salon_journal="discussion"), "bot.salon_journal : "),
    "salon du bot inconnu": (lambda d: d["bot"].update(salon_invitation="zzz"), "bot.salon_invitation : "),
    "salon du bot vocal": (lambda d: d["bot"].update(salon_invitation="Salon vocal"), "bot.salon_invitation : "),
    "alerte visible des candidats": (lambda d: d["bot"].update(salon_alerte="candidatures"), "bot.salon_alerte : "),
    "webhook vers salon inconnu": (lambda d: d["bot"].update(salons_webhooks=["zzz"]), "bot.salons_webhooks[0] : "),
    "texte inconnu": (lambda d: d["textes"].update(bonjour="x"), "textes.bonjour : clé inconnue"),
    "module inconnu": (lambda d: d["modules"].update(espion={"actif": True}), "modules.espion : clé inconnue"),
    "module sans salon": (lambda d: d["modules"]["operations"].pop("salon"), "modules.operations.salon : "),
    "heure invalide": (lambda d: d["modules"]["classement"].update(heure="25:00"), "modules.classement.heure : "),
    "coordonnees visibles des invites": (
        lambda d: d["modules"]["operations"].update(salon="diplomatie"), "modules.operations.salon : "),
    "coordonnees visibles de tous": (
        lambda d: d["modules"]["inactifs"].update(salon="regles"), "modules.inactifs.salon : "),
}


@pytest.mark.parametrize("cas", REFUS)
def test_refus(donnees, cas):
    modifier, attendu = REFUS[cas]
    trouvees = erreurs_apres(donnees, modifier)
    assert any(attendu in e for e in trouvees), trouvees


def test_toutes_les_erreurs_sortent_en_une_fois(donnees):
    def modifier(d):
        d["univers"] = "x"
        d["langue"] = "x"
        d["roles"][0]["couleur"] = "x"
    assert len(erreurs_apres(donnees, modifier)) == 3


# --- Pièges du format YAML --------------------------------------------------

TEXTE = EXEMPLE.read_text(encoding="utf-8")


def test_couleur_sans_guillemets_est_expliquee():
    texte = TEXTE.replace(
        '  - {cle: joueur, nom: "Joueur", couleur: "#3498DB"}',
        '  - cle: joueur\n    nom: "Joueur"\n    couleur: #3498DB')
    assert texte != TEXTE
    trouvees = erreurs(texte)
    assert len(trouvees) == 1
    assert trouvees[0].startswith("roles[2].couleur : ") and "guillemets" in trouvees[0]


def test_heure_sans_guillemets_est_expliquee():
    trouvees = erreurs(TEXTE.replace('heure: "08:00"', "heure: 12:30"))
    assert len(trouvees) == 1
    assert trouvees[0].startswith("modules.classement.heure : ") and "guillemets" in trouvees[0]


def test_cle_en_double_est_refusee_avec_sa_ligne():
    trouvees = erreurs('univers: "s1-xx"\nlangue: "fr"\nunivers: "s2-xx"\n')
    assert trouvees == ["ligne 3 : la clé « univers » est écrite deux fois."]


def test_syntaxe_incorrecte_donne_la_ligne():
    trouvees = erreurs('univers: "s1-xx"\nlangue: [fr\nfuseau: "x"\n')
    assert len(trouvees) == 1 and trouvees[0].startswith("ligne ")


@pytest.mark.parametrize("texte", ["", "# rien\n", "- a\n", "bonjour", "nom: 2026-13-45\n", "? [a]\n: b\n"])
def test_contenu_inattendu_est_refuse_sans_trace_python(texte):
    assert erreurs(texte)


FAUX_TOKEN = "A" * 24 + "." + "B" * 6 + "." + "C" * 30
FAUX_WEBHOOK = "https://discord.com/api/webhooks/" + "1" * 18 + "/" + "D" * 40


@pytest.mark.parametrize("secret", [FAUX_TOKEN, FAUX_WEBHOOK])
@pytest.mark.parametrize("prefixe", ['secret: "', "# "])
def test_un_secret_est_refuse_sans_etre_repete(secret, prefixe):
    trouvees = erreurs(TEXTE + prefixe + secret + ('"' if '"' in prefixe else "") + "\n")
    assert len(trouvees) == 1
    assert f"ligne {TEXTE.count(chr(10)) + 1} : " in trouvees[0]
    assert secret not in trouvees[0] and secret[-30:] not in trouvees[0]


# --- Lecture du fichier -----------------------------------------------------

def test_fichier_absent(tmp_path):
    with pytest.raises(ErreurConfiguration, match="introuvable"):
        charger(tmp_path / "absent.yaml")


def test_repertoire_a_la_place_du_fichier(tmp_path):
    with pytest.raises(ErreurConfiguration, match="illisible"):
        charger(tmp_path)


def test_fichier_qui_n_est_pas_en_utf8(tmp_path):
    fichier = tmp_path / "latin1.yaml"
    fichier.write_bytes("nom: \"Équipe\"".encode("latin-1"))
    with pytest.raises(ErreurConfiguration, match="UTF-8"):
        charger(fichier)


def test_fichier_enregistre_par_le_bloc_notes_de_windows(tmp_path):
    fichier = tmp_path / "bom.yaml"
    fichier.write_bytes(b"\xef\xbb\xbf" + TEXTE.replace("\n", "\r\n").encode("utf-8"))
    assert charger(fichier).categories[0].salons[0].guide == charger(EXEMPLE).categories[0].salons[0].guide


# --- Robustesse -------------------------------------------------------------

def chemins(noeud, prefixe=()):
    cles = noeud.items() if isinstance(noeud, dict) else enumerate(noeud) if isinstance(noeud, list) else ()
    for cle, enfant in cles:
        yield (*prefixe, cle)
        yield from chemins(enfant, (*prefixe, cle))


@pytest.mark.parametrize("absurde", [None, 5, -1.5, True, "zzz", "", [], [None], [[1]], {}, {"a": 1}, {1: 2}],
                         ids=repr)
def test_une_valeur_absurde_ne_provoque_jamais_d_erreur_python(donnees, absurde):
    for chemin in list(chemins(donnees)):
        essai = copy.deepcopy(donnees)
        cible = essai
        for cle in chemin[:-1]:
            cible = cible[cle]
        cible[chemin[-1]] = absurde
        try:
            _Validation().configuration(essai)
        except ErreurConfiguration:
            pass
        except Exception as exc:  # noqa: BLE001
            pytest.fail(f"{chemin} = {absurde!r} : {exc!r}")


def test_une_section_roles_absente_ne_noie_pas_l_erreur_utile(donnees):
    assert erreurs_apres(donnees, lambda d: d.pop("roles")) == ["roles : champ obligatoire."]


def test_les_listes_facultatives_peuvent_etre_vides(donnees):
    donnees["fonctions"]["specialites"] = []
    donnees["bot"]["salons_webhooks"] = []
    donnees["modules"]["inactifs"]["alliances_protegees"] = []
    assert analyser(yaml.safe_dump(donnees)).fonctions.specialites == ()
