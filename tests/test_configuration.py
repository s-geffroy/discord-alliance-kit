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
    "role nomme @everyone": (lambda d: d["roles"][2].update(nom="@everyone"), "roles[2].nom : "),
    "role nomme Everyone": (lambda d: d["roles"][2].update(nom="Everyone"), "roles[2].nom : "),
    "role nomme here": (lambda d: d["roles"][2].update(nom="@here"), "roles[2].nom : "),
    "espace au bout d'un role": (lambda d: d["roles"][1].update(nom="Nouveau "), "roles[1].nom : "),
    "retour a la ligne dans un role": (lambda d: d["roles"][1].update(nom="A\nB"), "roles[1].nom : "),
    "espace au bout d'une categorie": (lambda d: d["categories"][1].update(nom="Accueil "), "categories[1].nom : "),
    "espace au bout d'un salon vocal": (lambda d: salon(d, "Salon vocal").update(nom=" Salon vocal"), "salons[0].nom : "),
    "retour a la ligne dans l'alliance": (lambda d: d["alliance"].update(nom="A\n\nRoles"), "alliance.nom : "),
    "alerte vers les candidats": (lambda d: d["fonctions"].update(alerte="nouveau"), "fonctions.alerte : "),
    "alerte vers les invites": (lambda d: d["fonctions"].update(alerte="visiteur"), "fonctions.alerte : "),
    "rang candidat": (lambda d: d["roles"].insert(2, d["roles"].pop(0)), "au-dessus de « candidat »"),
    "rang invite": (lambda d: d["roles"].insert(2, d["roles"].pop(1)), "au-dessus de « invite »"),
    "rang membre": (lambda d: d["roles"].insert(5, d["roles"].pop(2)), "au-dessus de « membre »"),
    "trop de roles": (
        lambda d: d["roles"].extend({"cle": f"r{i}", "nom": f"R{i}", "couleur": "#000000"} for i in range(250)),
        "roles : 250"),
    "trop de salons sur le serveur": (
        lambda d: d["categories"].extend(
            {"nom": f"C{i}", "salons": [{"nom": f"c{i}-{j}", "type": "texte", "acces": ["staff"]}
                                        for j in range(50)]} for i in range(10)),
        "categories : 500"),
    "module inactif vers salon inconnu": (
        lambda d: d["modules"].update(operations={"actif": False, "salon": "zzz"}), "modules.operations.salon : "),
    "module inactif avec heure invalide": (
        lambda d: d["modules"].update(classement={"actif": False, "heure": 12}), "modules.classement.heure : "),
    "nom de salon sans lettre": (lambda d: salon(d, "regles").update(nom="!!!"), "lettres ou des chiffres"),
    "nom de salon ponctue": (lambda d: salon(d, "regles").update(nom="Règles !"), "« règles »"),
    "nom de salon avec tirets": (lambda d: salon(d, "regles").update(nom="mes - règles"), "« mes-règles »"),
    "specialite en double": (
        lambda d: d["fonctions"].update(specialites=["attaque", "attaque"]), "fonctions.specialites[1] : "),
    "webhook en double": (
        lambda d: d["bot"].update(salons_webhooks=["reperage", "reperage"]), "bot.salons_webhooks[1] : "),
    "webhook visible de tous": (lambda d: d["bot"].update(salons_webhooks=["regles"]), "bot.salons_webhooks[0] : "),
    "invitation vers un salon cache": (lambda d: d["bot"].update(salon_invitation="conseil"), "bot.salon_invitation : "),
    "fuseau de la machine": (lambda d: d.update(fuseau="localtime"), "fuseau : "),
    "fuseau factice": (lambda d: d.update(fuseau="Factory"), "fuseau : "),
    "titre d'alerte trop long": (lambda d: d["textes"].update(alerte_titre="a" * 201), "200 caractères"),
    "lecture seule sur un vocal": (
        lambda d: salon(d, "Salon vocal").update(lecture_seule=True), "salons[0].lecture_seule : "),
    "commande inconnue": (lambda d: d.update(commandes={"bannir": "x"}), "commandes.bannir : clé inconnue"),
    "commande avec majuscule": (lambda d: d.update(commandes={"membre": "Valider"}), "commandes.membre : "),
    "commande avec espace": (lambda d: d.update(commandes={"membre": "mon membre"}), "commandes.membre : "),
    "commande avec barre": (lambda d: d.update(commandes={"membre": "/membre"}), "commandes.membre : "),
    "commande trop longue": (lambda d: d.update(commandes={"membre": "a" * 33}), "commandes.membre : "),
    "commandes identiques": (lambda d: d.update(commandes={"membre": "x", "invite": "x"}), "commandes.invite : "),
    "commande prenant le nom d'une autre": (lambda d: d.update(commandes={"membre": "alerte"}), "est déjà utilisé"),
    "libelle de specialite trop long": (
        lambda d: d["textes"].update(specialite_aucune="a" * 101), "textes.specialite_aucune : "),
    "trop de specialites": (
        lambda d: (d["roles"].__setitem__(slice(3, 3), [
            {"cle": f"s{i}", "nom": f"S{i}", "couleur": "#000000"} for i in range(24)]),
            d["fonctions"].update(specialites=[f"s{i}" for i in range(24)])),
        "fonctions.specialites : 23"),
    "libelles de specialite identiques": (
        lambda d: d["textes"].update(specialite_aucune="Rien", specialite_toutes="Rien"), "textes.specialite_toutes : "),
    "libelle egal a une specialite": (
        lambda d: d["textes"].update(specialite_aucune="Équipe attaque"), "textes.specialite_aucune : "),
    "liste vide": (lambda d: d.update(roles=[]), "roles : une liste non vide"),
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


def test_couleur_sans_guillemets_entre_accolades_est_expliquee_a_la_bonne_ligne():
    # C'est la forme de l'exemple livré : le commentaire avale aussi l'accolade.
    lignes = TEXTE.splitlines()
    numero = next(i for i, l in enumerate(lignes, 1) if "cle: chef" in l)
    trouvees = erreurs(TEXTE.replace('"#F1C40F"', "#F1C40F"))
    assert len(trouvees) == 1
    assert trouvees[0].startswith(f"ligne {numero} : ") and "guillemets" in trouvees[0]
    assert "#F1C40F" in trouvees[0]


def test_la_fusion_yaml_n_est_pas_prise_pour_un_doublon():
    texte = TEXTE.replace(
        '      - {nom: "discussion", type: texte, acces: [interne]}',
        '      - &base {nom: "discussion", type: texte, acces: [interne]}\n'
        '      - &autre {<<: *base, nom: "discussion-2"}\n'
        '      - {<<: *autre, nom: "discussion-3"}')
    noms = [s.nom for s in analyser(texte).categories[2].salons]
    assert noms[1:4] == ["discussion", "discussion-2", "discussion-3"]


@pytest.mark.parametrize("texte", ["a: !!bool oui", "a: !!timestamp zut", "a: !!map [x]", "[" * 3000,
                                   "a: &a [*a]", "a: !!python/name:os.system x"], ids=lambda t: t[:25])
def test_yaml_atypique_est_refuse_sans_trace_python(texte):
    assert erreurs(texte)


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
FAUX_TOKEN_LONG = "A" * 28 + "." + "B" * 6 + "." + "C" * 38
FAUX_TOKEN_COURT = "A" * 23 + "." + "B" * 6 + "." + "C" * 27
_FIN = "webhooks/" + "1" * 18 + "/" + "D" * 40
FAUX_WEBHOOKS = [f"https://{hote}/api/{version}{_FIN}"
                 for hote in ("discord.com", "discordapp.com", "ptb.discord.com") for version in ("", "v10/")]


FAUX_WEBHOOKS += [
    "https:\\/\\/discord.com\\/api\\/" + _FIN.replace("/", "\\/"),  # copié d'un JSON
    "https://discord.com:443//api/" + _FIN,
    "https%3A%2F%2Fdiscord.com%2Fapi%2F" + _FIN.replace("/", "%2F"),
    "1" * 18 + "/" + "D" * 68,
]


@pytest.mark.parametrize("secret", [FAUX_TOKEN, FAUX_TOKEN_COURT, FAUX_TOKEN_LONG, *FAUX_WEBHOOKS])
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


@pytest.mark.parametrize("section", ["textes", "modules"])
def test_une_section_facultative_videe_compte_comme_absente(donnees, section):
    # Commenter la seule ligne d'une section la laisse vide.
    donnees[section] = None
    analyser(yaml.safe_dump(donnees))


def test_des_champs_facultatifs_vides_comptent_comme_absents(donnees):
    donnees["fonctions"]["specialites"] = None
    donnees["bot"]["salons_webhooks"] = None
    salon(donnees, "regles").update(sujet="", guide=None, lecture_seule=None)
    regles = analyser(yaml.safe_dump(donnees)).categories[0].salons[0]
    assert (regles.sujet, regles.guide, regles.lecture_seule) == ("", None, False)


def test_un_guide_de_2000_caracteres_marqueur_compris_est_accepte(donnees):
    marqueur = len("\n\n-# [EXM:guide:regles]")
    salon(donnees, "regles")["guide"] = "a" * (2000 - marqueur)
    analyser(yaml.safe_dump(donnees))
    salon(donnees, "regles")["guide"] += "a"
    assert len(erreurs(yaml.safe_dump(donnees))) == 1


def test_l_exemple_de_la_specification_est_valide():
    spec = (EXEMPLE.parent.parent / "specs" / "SPEC.md").read_text(encoding="utf-8")
    analyser(spec.split("```yaml\n")[1].split("```")[0])


@pytest.mark.parametrize("texte", [
    "Ne publiez jamais une adresse discord.com/api/webhooks/ ni un token.",
    "_" * 30 + "." + "_" * 30 + "." + "_" * 30,
    "documentation-de-l-alliance.serveur-interne.un-nom-de-domaine-tres-long",
])
def test_un_texte_legitime_n_est_pas_pris_pour_un_secret(donnees, texte):
    salon(donnees, "regles")["guide"] = texte
    analyser(yaml.safe_dump(donnees, width=1000))


def test_un_token_coupe_sur_deux_lignes_est_reconnu(donnees):
    coupe = FAUX_TOKEN[:30] + "\\\n      " + FAUX_TOKEN[30:]
    trouvees = erreurs(TEXTE.replace('sujet: "Règles du serveur"', f'sujet: "{coupe}"'))
    assert len(trouvees) == 1 and "token" in trouvees[0]


INCONNU = "Zz9" * 14  # secret d'une forme que le kit ne connaît pas


@pytest.mark.parametrize("modifier", [
    lambda d: d.update({INCONNU: 1}),
    lambda d: d["roles"][0].update(couleur=INCONNU),
    lambda d: d["fonctions"].update(membre=INCONNU),
    lambda d: d["bot"].update(salon_journal=INCONNU),
    lambda d: d["bot"].update(salons_webhooks=[INCONNU]),
    lambda d: salon(d, "regles").update(nom=INCONNU),
    lambda d: [s.update(nom=INCONNU.lower()) for s in d["categories"][0]["salons"][:2]],
])
def test_une_longue_valeur_sans_espace_n_est_jamais_recopiee(donnees, modifier):
    trouvees = erreurs_apres(donnees, modifier)
    assert INCONNU.lower() not in "\n".join(trouvees).lower()


def test_une_longue_cle_en_double_n_est_pas_recopiee():
    assert INCONNU not in erreurs(f"{INCONNU}: 1\n{INCONNU}: 2\n")[0]


def test_des_alias_imbriques_ne_produisent_pas_un_message_demesure(donnees):
    bombe = "x: &a0 [z, z]\n" + "".join(f"x{i}: &a{i} [*a{i - 1}, *a{i - 1}]\n" for i in range(1, 40))
    trouvees = erreurs(bombe + "roles:\n  - {cle: a, nom: A, couleur: *a39}\n")
    assert sum(map(len, trouvees)) < 10_000


def test_les_commandes_gardent_leur_nom_par_defaut_sauf_choix_contraire(donnees):
    assert charger(EXEMPLE).commandes == {nom: nom for nom in (
        "membre", "invite", "candidat", "invitation", "specialite", "alerte")}
    donnees["commandes"] = {"membre": "accréditer", "invite": "membre"}
    commandes = analyser(yaml.safe_dump(donnees)).commandes
    assert (commandes["membre"], commandes["invite"], commandes["alerte"]) == ("accréditer", "membre", "alerte")
