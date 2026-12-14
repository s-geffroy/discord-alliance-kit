"""Lecture et validation de la configuration YAML. Ni réseau, ni Discord.

Toutes les erreurs sont réunies, puis levées en une fois, en français : le
fichier est écrit par des personnes qui ne sont pas développeuses.
"""

import re
import zoneinfo
from dataclasses import dataclass
from pathlib import Path

import yaml

TOUS = "everyone"  # nom du rôle que Discord donne à tous les membres

# Limites imposées par Discord.
MAX_NOM = 100
MAX_SUJET = 1024
MAX_MESSAGE = 2000
MAX_SALONS_PAR_CATEGORIE = 50

TEXTES_PAR_DEFAUT = {
    "alerte_titre": "ALERTE ROUGE",
    "alerte_envoyee": "Alerte transmise.",
    "bot_en_ligne": "Bot en ligne.",
    "refus_acces": "Accréditation insuffisante.",
    "hors_service": "Commande non disponible ici.",
}

# Réglages de chaque module, en plus de « actif ».
MODULES = {
    "fiches": (),
    "inactifs": ("salon", "alliances_protegees"),
    "classement": ("salon", "heure"),
    "operations": ("salon",),
    "ghosting": (),
}
MODULES_AVEC_COORDONNEES = ("inactifs", "operations")

_SECRETS = re.compile(
    r"[\w-]{23,}\.[\w-]{6,}\.[\w-]{27,}"          # token de bot
    r"|discord(?:app)?\.com/api/(?:v\d+/)?webhooks/",
    re.IGNORECASE,
)
_PONCTUATION_REFUSEE = re.compile(r"[!\"#$%&'()*+,./:;<=>?@\[\\\]^`{|}~]")
_GUILLEMETS = "Écrivez la valeur entre guillemets."
_ABSENT = object()


class ErreurConfiguration(Exception):
    """Configuration refusée ; `erreurs` contient une phrase par problème."""

    def __init__(self, erreurs):
        self.erreurs = list(erreurs)
        super().__init__("\n".join(self.erreurs))


@dataclass(frozen=True)
class Role:
    cle: str
    nom: str
    couleur: int


@dataclass(frozen=True)
class Fonctions:
    candidat: str
    invite: str
    membre: str
    conseil: str
    direction: str
    alerte: str
    specialites: tuple[str, ...]

    @property
    def staff(self):
        return (self.conseil, self.direction)

    @property
    def interne(self):
        return (self.membre, *self.staff)


@dataclass(frozen=True)
class Salon:
    nom: str
    type: str
    sujet: str
    roles_acces: tuple[str, ...]
    lecture_seule: bool
    guide: str | None

    @property
    def vocal(self):
        return self.type == "vocal"


@dataclass(frozen=True)
class Categorie:
    nom: str
    salons: tuple[Salon, ...]


@dataclass(frozen=True)
class Bot:
    salon_invitation: str
    salon_journal: str
    salon_alerte: str
    salons_webhooks: tuple[str, ...]


@dataclass(frozen=True)
class Configuration:
    nom: str
    tag: str
    univers: str
    langue: str
    fuseau: str
    roles: tuple[Role, ...]  # du rang le plus bas au plus haut
    fonctions: Fonctions
    categories: tuple[Categorie, ...]
    bot: Bot
    textes: dict[str, str]
    modules: dict[str, dict]

    @property
    def nom_serveur(self):
        return nom_serveur(self.tag, self.nom)


def nom_serveur(tag, nom):
    return f"[{tag}] {nom}"


def texte_guide(tag, salon, guide):
    """Message épinglé : le marqueur permet de le retrouver sans le republier."""
    return f"{guide}\n\n-# [{tag}:guide:{salon}]"


def charger(chemin: Path) -> Configuration:
    try:
        texte = Path(chemin).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise ErreurConfiguration([f"{chemin} : fichier introuvable."]) from None
    except UnicodeDecodeError:
        raise ErreurConfiguration([f"{chemin} : enregistrez le fichier en UTF-8."]) from None
    except OSError:
        raise ErreurConfiguration([f"{chemin} : fichier illisible."]) from None
    return analyser(texte)


def analyser(texte: str) -> Configuration:
    _refuser_les_secrets(texte)
    return _Validation().configuration(_lire_yaml(texte))


def _refuser_les_secrets(texte):
    # Recherche dans le texte brut : un secret en commentaire est aussi dangereux.
    erreurs = [
        f"ligne {numero} : un token ou une URL de webhook est écrit dans le fichier. "
        "Retirez-le, puis révoquez-le dans Discord si le fichier a été partagé."
        for numero, ligne in enumerate(texte.splitlines(), 1) if _SECRETS.search(ligne)
    ]
    if erreurs:
        raise ErreurConfiguration(erreurs)


class _Chargeur(yaml.SafeLoader):
    """SafeLoader qui refuse les clés en double, que PyYAML écrase sans prévenir."""

    def construct_mapping(self, node, deep=False):
        vues = set()
        for cle, _ in node.value:
            if isinstance(cle, yaml.ScalarNode):
                if cle.value in vues:
                    raise ErreurConfiguration([
                        f"ligne {cle.start_mark.line + 1} : la clé « {cle.value} » est écrite deux fois."])
                vues.add(cle.value)
        return super().construct_mapping(node, deep)


def _lire_yaml(texte):
    try:
        return yaml.load(texte, Loader=_Chargeur)
    except yaml.MarkedYAMLError as exc:
        marque = exc.problem_mark or exc.context_mark
        debut = f"ligne {marque.line + 1} : " if marque else ""
        raise ErreurConfiguration([
            f"{debut}syntaxe YAML incorrecte. Vérifiez l'alignement, les guillemets et les crochets."]) from None
    except (yaml.YAMLError, ValueError):
        raise ErreurConfiguration(["Le fichier contient une valeur illisible. " + _GUILLEMETS]) from None


class _Validation:
    def __init__(self):
        self.erreurs = []

    def erreur(self, chemin, message):
        self.erreurs.append(f"{chemin} : {message}")

    # --- Lecture d'une valeur : renvoie None après avoir noté une erreur ------

    def section(self, valeur, chemin, obligatoires, facultatives=()):
        """Contrôle une section et ses clés ; une section invalide devient vide."""
        prefixe = f"{chemin}." if chemin else ""
        if not isinstance(valeur, dict):
            self.erreur(chemin or "fichier", "une section « clé: valeur » est attendue.")
            return None
        for cle in valeur:
            if cle not in obligatoires and cle not in facultatives:
                self.erreur(f"{prefixe}{cle}", "clé inconnue. Attendu : "
                            + ", ".join((*obligatoires, *facultatives)) + ".")
        for cle in obligatoires:
            if cle not in valeur:
                self.erreur(f"{prefixe}{cle}", "champ obligatoire.")
        return valeur

    def liste(self, valeur, chemin, vide_permise=False):
        if valeur is _ABSENT or (vide_permise and valeur == []):
            return []
        if not isinstance(valeur, list) or not valeur:
            self.erreur(chemin, "une liste est attendue." if vide_permise else "une liste non vide est attendue.")
            return []
        return valeur

    def texte(self, valeur, chemin, maximum=None):
        if valeur is _ABSENT:
            return None
        if not isinstance(valeur, str):
            self.erreur(chemin, "un texte est attendu. " + _GUILLEMETS)
            return None
        if not valeur.strip():
            self.erreur(chemin, "le texte est vide.")
            return None
        if maximum and len(valeur) > maximum:
            self.erreur(chemin, f"{maximum} caractères au plus.")
            return None
        return valeur

    def booleen(self, valeur, chemin):
        if not isinstance(valeur, bool):
            self.erreur(chemin, "true ou false est attendu, sans guillemets.")
            return False
        return valeur

    def unique(self, valeur, chemin, vus):
        if valeur is not None and valeur in vus:
            self.erreur(chemin, f"« {valeur} » est déjà utilisé.")
        vus.add(valeur)

    # --- Sections -------------------------------------------------------------

    def configuration(self, donnees):
        donnees = self.section(
            donnees, "",
            ("alliance", "univers", "langue", "fuseau", "roles", "fonctions", "categories", "bot"),
            ("textes", "modules")) or {}
        nom, tag = self.alliance(donnees.get("alliance", _ABSENT))
        univers = self.univers(donnees.get("univers", _ABSENT))
        langue = self.langue(donnees.get("langue", _ABSENT))
        fuseau = self.fuseau(donnees.get("fuseau", _ABSENT))
        roles = self.roles(donnees.get("roles", _ABSENT))
        fonctions = self.fonctions(donnees.get("fonctions", _ABSENT), [r.cle for r in roles])
        categories = self.categories(donnees.get("categories", _ABSENT), fonctions, roles, tag)
        salons = {s.nom: s for c in categories for s in c.salons}
        bot = self.bot(donnees.get("bot", _ABSENT), salons, fonctions)
        textes = self.textes(donnees.get("textes", {}))
        modules = self.modules(donnees.get("modules", {}), salons, fonctions)
        if self.erreurs:
            raise ErreurConfiguration(self.erreurs)
        return Configuration(nom, tag, univers, langue, fuseau, roles, fonctions,
                             categories, bot, textes, modules)

    def alliance(self, valeur):
        if valeur is _ABSENT or (valeur := self.section(valeur, "alliance", ("nom", "tag"))) is None:
            return None, None
        nom = self.texte(valeur.get("nom", _ABSENT), "alliance.nom")
        tag = self.texte(valeur.get("tag", _ABSENT), "alliance.tag")
        if tag and re.search(r"[\[\]:\s]", tag):
            self.erreur("alliance.tag", "sans crochet, deux-points ni espace. Exemple : \"EXM\".")
            tag = None
        if nom and tag and len(nom_serveur(tag, nom)) > MAX_NOM:
            self.erreur("alliance.nom", f"« [tag] nom » ne doit pas dépasser {MAX_NOM} caractères.")
        return nom, tag

    def univers(self, valeur):
        valeur = self.texte(valeur, "univers")
        if valeur and not re.fullmatch(r"s[0-9]+-[a-z]{2,3}", valeur):
            self.erreur("univers", "forme attendue : \"s999-xx\", comme dans l'adresse du jeu.")
        return valeur

    def langue(self, valeur):
        valeur = self.texte(valeur, "langue")
        if valeur and valeur != "fr":
            self.erreur("langue", "seule « fr » est disponible.")
        return valeur

    def fuseau(self, valeur):
        valeur = self.texte(valeur, "fuseau")
        if valeur:
            try:
                zoneinfo.ZoneInfo(valeur)
            except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
                self.erreur("fuseau", "fuseau inconnu. Exemple : \"Europe/Paris\".")
        return valeur

    def roles(self, valeur):
        roles, cles, noms = [], set(), set()
        for i, brut in enumerate(self.liste(valeur, "roles")):
            chemin = f"roles[{i}]"
            brut = self.section(brut, chemin, ("cle", "nom", "couleur"))
            if brut is None:
                continue
            cle = self.texte(brut.get("cle", _ABSENT), f"{chemin}.cle")
            nom = self.texte(brut.get("nom", _ABSENT), f"{chemin}.nom", MAX_NOM)
            if cle == TOUS:
                self.erreur(f"{chemin}.cle", f"« {TOUS} » est réservé.")
            self.unique(cle, f"{chemin}.cle", cles)
            self.unique(nom, f"{chemin}.nom", noms)
            roles.append(Role(cle, nom, self.couleur(brut.get("couleur", _ABSENT), f"{chemin}.couleur")))
        return tuple(roles)

    def couleur(self, valeur, chemin):
        if valeur is _ABSENT:
            return None
        if isinstance(valeur, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", valeur):
            return int(valeur[1:], 16)
        # Sans guillemets, « #3498DB » est un commentaire : la valeur est vide.
        lu = "la valeur est vide" if valeur is None else f"« {valeur} » n'est pas une couleur"
        self.erreur(chemin, f"{lu}. Attendu : \"#3498DB\", entre guillemets.")
        return None

    def fonctions(self, valeur, cles):
        """Renvoie None si une fonction manque : les contrôles d'accès sont alors sautés."""
        uniques = ("candidat", "invite", "membre", "conseil", "direction")
        if valeur is _ABSENT or (
                valeur := self.section(valeur, "fonctions", (*uniques, "alerte"), ("specialites",))) is None:
            return None
        avant = len(self.erreurs)
        trouves, vus = {}, set()
        for fonction in (*uniques, "alerte"):
            chemin = f"fonctions.{fonction}"
            cle = self.role_connu(valeur.get(fonction, _ABSENT), chemin, cles)
            trouves[fonction] = cle
            if cle is not None and fonction in uniques:
                self.unique(cle, chemin, vus)
        specialites = []
        for i, brut in enumerate(self.liste(valeur.get("specialites", _ABSENT), "fonctions.specialites", vide_permise=True)):
            chemin = f"fonctions.specialites[{i}]"
            cle = self.role_connu(brut, chemin, cles)
            if cle is None:
                continue
            if cle in vus:
                self.erreur(chemin, f"« {cle} » a déjà une autre fonction.")
            specialites.append(cle)
        if len(self.erreurs) > avant or None in trouves.values():
            return None
        rang = cles.index
        for bas, haut in (("candidat", "membre"), ("invite", "membre"),
                          ("membre", "conseil"), ("conseil", "direction")):
            if rang(trouves[bas]) >= rang(trouves[haut]):
                self.erreur(f"fonctions.{haut}", f"son rang doit être au-dessus de « {bas} ». "
                            "Les rôles s'écrivent du plus bas au plus haut.")
        for i, cle in enumerate(specialites):
            if rang(cle) >= rang(trouves["conseil"]):
                self.erreur(f"fonctions.specialites[{i}]", "son rang doit être sous « conseil ».")
        return Fonctions(**trouves, specialites=tuple(specialites))

    def role_connu(self, valeur, chemin, cles):
        cle = self.texte(valeur, chemin)
        if cle is not None and cle not in cles:
            if cles:  # sinon l'erreur utile est déjà sur « roles »
                self.erreur(chemin, f"le rôle « {cle} » n'existe pas dans « roles ».")
            return None
        return cle

    def categories(self, valeur, fonctions, roles, tag):
        categories, noms, noms_salons = [], set(), set()
        for i, brut in enumerate(self.liste(valeur, "categories")):
            chemin = f"categories[{i}]"
            brut = self.section(brut, chemin, ("nom", "salons"))
            if brut is None:
                continue
            nom = self.texte(brut.get("nom", _ABSENT), f"{chemin}.nom", MAX_NOM)
            self.unique(nom, f"{chemin}.nom", noms)
            bruts = self.liste(brut.get("salons", _ABSENT), f"{chemin}.salons")
            if len(bruts) > MAX_SALONS_PAR_CATEGORIE:
                self.erreur(f"{chemin}.salons", f"{MAX_SALONS_PAR_CATEGORIE} salons au plus par catégorie.")
            salons = [self.salon(s, f"{chemin}.salons[{j}]", fonctions, roles, tag, noms_salons)
                      for j, s in enumerate(bruts)]
            categories.append(Categorie(nom, tuple(s for s in salons if s)))
        return tuple(categories)

    def salon(self, brut, chemin, fonctions, roles, tag, noms):
        brut = self.section(brut, chemin, ("nom", "type", "acces"), ("sujet", "lecture_seule", "guide"))
        if brut is None:
            return None
        nom = self.texte(brut.get("nom", _ABSENT), f"{chemin}.nom", MAX_NOM)
        self.unique(nom, f"{chemin}.nom", noms)
        type_ = brut.get("type", _ABSENT)
        if type_ is not _ABSENT and type_ not in ("texte", "vocal"):
            self.erreur(f"{chemin}.type", "« texte » ou « vocal » est attendu.")
        if type_ == "texte" and nom:
            self.nom_salon_texte(nom, f"{chemin}.nom")
        if type_ == "vocal":
            for cle in ("sujet", "guide", "lecture_seule"):
                if cle in brut:
                    self.erreur(f"{chemin}.{cle}", "réservé aux salons de type « texte ».")
        sujet = self.texte(brut.get("sujet", _ABSENT), f"{chemin}.sujet", MAX_SUJET)
        guide = self.texte(brut.get("guide", _ABSENT), f"{chemin}.guide")
        if guide and nom and tag and len(texte_guide(tag, nom, guide)) > MAX_MESSAGE:
            self.erreur(f"{chemin}.guide", f"{MAX_MESSAGE} caractères au plus, marqueur du bot compris.")
        return Salon(nom, type_, sujet or "",
                     self.acces(brut.get("acces", _ABSENT), f"{chemin}.acces", fonctions, roles),
                     self.booleen(brut.get("lecture_seule", False), f"{chemin}.lecture_seule"), guide)

    def nom_salon_texte(self, nom, chemin):
        # Discord réécrit ces noms ; une relance ne retrouverait plus le salon.
        attendu = _PONCTUATION_REFUSEE.sub("", re.sub(r"\s+", "-", nom.strip().lower()))
        if nom != attendu:
            self.erreur(chemin, f"Discord transformerait ce nom. Écrivez « {attendu} ».")

    def acces(self, valeur, chemin, fonctions, roles):
        if valeur is _ABSENT:
            return ()
        niveaux = ("tous", "candidat", "invite", "interne", "staff")
        if not isinstance(valeur, list) or not valeur or any(
                not isinstance(v, str) or v not in niveaux for v in valeur):
            self.erreur(chemin, "une liste est attendue, parmi : " + ", ".join(niveaux) + ".")
            return ()
        if "tous" in valeur:
            return (TOUS,)
        if "staff" not in valeur and "interne" not in valeur:
            self.erreur(chemin, "ajoutez « staff » : il doit voir tous les salons.")
        if fonctions is None:
            return ()
        groupes = {"candidat": (fonctions.candidat,), "invite": (fonctions.invite,),
                   "interne": fonctions.interne, "staff": fonctions.staff}
        voulus = {cle for v in valeur for cle in groupes[v]}
        return tuple(r.cle for r in roles if r.cle in voulus)

    def bot(self, valeur, salons, fonctions):
        noms = ("salon_invitation", "salon_journal", "salon_alerte")
        if valeur is _ABSENT or (valeur := self.section(valeur, "bot", noms, ("salons_webhooks",))) is None:
            return None
        trouves = {n: self.salon_texte(valeur.get(n, _ABSENT), f"bot.{n}", salons) for n in noms}
        journal = salons.get(trouves["salon_journal"])
        if journal and fonctions and not set(journal.roles_acces) <= set(fonctions.staff):
            self.erreur("bot.salon_journal", "ce salon doit être réservé à « staff ».")
        self.reserve_aux_membres(trouves["salon_alerte"], "bot.salon_alerte", salons, fonctions)
        bruts = self.liste(valeur.get("salons_webhooks", _ABSENT), "bot.salons_webhooks", vide_permise=True)
        webhooks = [self.salon_texte(v, f"bot.salons_webhooks[{i}]", salons) for i, v in enumerate(bruts)]
        return Bot(**trouves, salons_webhooks=tuple(webhooks))

    def salon_texte(self, valeur, chemin, salons):
        nom = self.texte(valeur, chemin)
        if nom is None:
            return None
        if nom not in salons:
            if salons:  # sinon l'erreur utile est déjà sur « categories »
                self.erreur(chemin, f"le salon « {nom} » n'existe pas dans « categories ».")
            return None
        if salons[nom].vocal:
            self.erreur(chemin, "un salon de type « texte » est attendu.")
            return None
        return nom

    def reserve_aux_membres(self, nom, chemin, salons, fonctions):
        if nom and fonctions and not set(salons[nom].roles_acces) <= set(fonctions.interne):
            self.erreur(chemin, "des coordonnées y seront affichées : "
                        "ce salon doit être réservé à « interne » ou « staff ».")

    def textes(self, valeur):
        valeur = self.section(valeur, "textes", (), tuple(TEXTES_PAR_DEFAUT)) or {}
        return TEXTES_PAR_DEFAUT | {
            cle: self.texte(v, f"textes.{cle}", MAX_MESSAGE)
            for cle, v in valeur.items() if cle in TEXTES_PAR_DEFAUT}

    def modules(self, valeur, salons, fonctions):
        valeur = self.section(valeur, "modules", (), tuple(MODULES)) or {}
        return {nom: self.module(nom, brut, salons, fonctions)
                for nom, brut in valeur.items() if nom in MODULES}

    def module(self, nom, brut, salons, fonctions):
        chemin = f"modules.{nom}"
        brut = self.section(brut, chemin, ("actif",), MODULES[nom])
        if brut is None:
            return {}
        if not self.booleen(brut.get("actif", False), f"{chemin}.actif"):
            return dict(brut)
        if nom in ("classement", "operations") and "salon" not in brut:
            self.erreur(f"{chemin}.salon", "champ obligatoire.")
        if "salon" in brut:
            salon = self.salon_texte(brut["salon"], f"{chemin}.salon", salons)
            if nom in MODULES_AVEC_COORDONNEES:
                self.reserve_aux_membres(salon, f"{chemin}.salon", salons, fonctions)
        if nom == "classement":
            heure = brut.get("heure")
            if not isinstance(heure, str) or not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", heure):
                self.erreur(f"{chemin}.heure", "attendu : \"08:00\", entre guillemets.")
        protegees = f"{chemin}.alliances_protegees"
        for i, tag in enumerate(self.liste(brut.get("alliances_protegees", _ABSENT), protegees, vide_permise=True)):
            self.texte(tag, f"{protegees}[{i}]")
        return dict(brut)
