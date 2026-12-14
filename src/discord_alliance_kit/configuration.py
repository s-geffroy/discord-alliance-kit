"""Lecture et validation de la configuration YAML. Ni réseau, ni Discord.

Toutes les erreurs sont réunies, puis levées en une fois, en français : le
fichier est écrit par des personnes qui ne sont pas développeuses.
"""

import re
import unicodedata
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
MAX_SALONS = 500  # catégories comprises
MAX_ROLES = 250

MAX_TITRE_ALERTE = 200  # laisse la place de la mention et de la description
MAX_SPECIALITES = 23  # Discord limite un choix à 25 ; deux servent à « aucune » et « toutes »

COMMANDES = ("membre", "invite", "candidat", "invitation", "specialite", "alerte")

TEXTES_PAR_DEFAUT = {
    "alerte_titre": "ALERTE ROUGE",
    "alerte_envoyee": "Alerte transmise.",
    "bot_en_ligne": "Bot en ligne.",
    "refus_acces": "Accréditation insuffisante.",
    "hors_service": "Commande non disponible ici.",
    "specialite_aucune": "Aucune",
    "specialite_toutes": "Toutes",
}
_MAX_TEXTES = {"alerte_titre": MAX_TITRE_ALERTE, "specialite_aucune": MAX_NOM, "specialite_toutes": MAX_NOM}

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
    r"(?<![\w-])[a-z0-9_-]{23,28}\.[a-z0-9_-]{6,7}\.[a-z0-9_-]{27,}(?![\w-])"  # token de bot
    r"|webhooks(?:\\?/|%2F)+\d{17,20}"  # URL de webhook, même échappée ou encodée
    r"|(?<!\d)\d{17,20}/[\w-]{60,}",  # identifiant et token de webhook sans l'adresse
    re.IGNORECASE | re.ASCII,
)
_PONCTUATION_REFUSEE = re.compile(r"[!\"#$%&'()*+,./:;<=>?@\[\\\]^`{|}~]")
_COULEUR_NUE = re.compile(r"couleur:\s+(#[0-9A-Fa-f]{6})\b")
_GUILLEMETS = "Écrivez la valeur entre guillemets."
_ABSENT = object()


def _citer(valeur):
    """Valeur à montrer dans une erreur. Un secret d'une forme inconnue ne doit pas y figurer."""
    if not isinstance(valeur, (str, int, float)):
        return "cette valeur"
    texte = str(valeur)
    if len(texte) > MAX_NOM or re.search(r"\S{32}", texte):
        return "« valeur longue masquée »"
    return f"« {texte} »"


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
    commandes: dict[str, str]  # fonction -> nom affiché dans Discord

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
    donnees = _lire_yaml(texte)
    if any(_SECRETS.search(t) for t in _textes(donnees)):  # secret coupé sur deux lignes
        raise ErreurConfiguration([f"Le fichier contient {_SECRET_TROUVE}"])
    return _Validation().configuration(donnees)


_SECRET_TROUVE = ("un token ou une URL de webhook. Retirez-le, "
                  "puis révoquez-le dans Discord si le fichier a été partagé.")


def _refuser_les_secrets(texte):
    # Recherche dans le texte brut : un secret en commentaire est aussi dangereux.
    erreurs = [
        f"ligne {numero} : cette ligne contient {_SECRET_TROUVE}"
        for numero, ligne in enumerate(texte.splitlines(), 1) if _SECRETS.search(ligne)
    ]
    if erreurs:
        raise ErreurConfiguration(erreurs)


def _textes(donnees):
    """Tous les textes du document. Chaque nœud est vu une fois, même répété par des alias."""
    pile, vus = [donnees], set()
    while pile:
        noeud = pile.pop()
        if isinstance(noeud, str):
            yield noeud
        elif isinstance(noeud, (dict, list)) and id(noeud) not in vus:
            vus.add(id(noeud))
            pile.extend([*noeud, *noeud.values()] if isinstance(noeud, dict) else noeud)


def _refuser_les_cles_en_double(racine):
    # PyYAML garde la dernière sans prévenir. Contrôle fait avant la
    # construction, qui développe les fusions « <<: ».
    pile, vus = [racine], set()
    while pile:
        noeud = pile.pop()
        if id(noeud) in vus or not isinstance(noeud, yaml.CollectionNode):
            continue
        vus.add(id(noeud))
        if isinstance(noeud, yaml.SequenceNode):
            pile.extend(noeud.value)
            continue
        cles = set()
        for cle, valeur in noeud.value:
            pile.extend((cle, valeur))
            if isinstance(cle, yaml.ScalarNode):
                if cle.value in cles:
                    raise ErreurConfiguration([
                        f"ligne {cle.start_mark.line + 1} : la clé {_citer(cle.value)} est écrite deux fois."])
                cles.add(cle.value)


def _lire_yaml(texte):
    chargeur = None
    try:
        chargeur = yaml.SafeLoader(texte)
        racine = chargeur.get_single_node()
        if racine is None:
            return None
        _refuser_les_cles_en_double(racine)
        return chargeur.construct_document(racine)
    except ErreurConfiguration:
        raise
    except yaml.MarkedYAMLError as exc:
        # « {couleur: #3498DB} » : le commentaire avale aussi l'accolade, et
        # PyYAML signale une ligne qui n'a rien à voir.
        nues = [(n, m[1]) for n, ligne in enumerate(texte.splitlines(), 1) if (m := _COULEUR_NUE.search(ligne))]
        if nues:
            raise ErreurConfiguration(
                f"ligne {n} : écrivez la couleur entre guillemets : \"{couleur}\"." for n, couleur in nues) from None
        marque = exc.problem_mark or exc.context_mark
        debut = f"ligne {marque.line + 1} : " if marque else ""
        raise ErreurConfiguration([
            f"{debut}syntaxe YAML incorrecte. Vérifiez l'alignement, les guillemets et les crochets."]) from None
    except Exception:  # PyYAML laisse échapper KeyError, TypeError, RecursionError…
        raise ErreurConfiguration(["Le fichier contient une valeur illisible. " + _GUILLEMETS]) from None
    finally:
        if chargeur:
            chargeur.dispose()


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
                nom = cle if _citer(cle) == f"« {cle} »" else "(clé masquée)"
                self.erreur(f"{prefixe}{nom}", "clé inconnue. Attendu : "
                            + ", ".join((*obligatoires, *facultatives)) + ".")
        for cle in obligatoires:
            if cle not in valeur:
                self.erreur(f"{prefixe}{cle}", "champ obligatoire.")
        return valeur

    def liste(self, valeur, chemin, vide_permise=False):
        if valeur is _ABSENT or (vide_permise and (valeur is None or valeur == [])):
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

    def nom(self, valeur, chemin, maximum=MAX_NOM):
        """Texte d'une ligne, sans espace au bord : il sert à retrouver l'objet sur Discord."""
        valeur = self.texte(valeur, chemin, maximum)
        if valeur is None:
            return None
        if any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in valeur):
            self.erreur(chemin, "une seule ligne est attendue.")
            return None
        if valeur != valeur.strip():
            self.erreur(chemin, "retirez l'espace au début ou à la fin.")
            return None
        return valeur

    def booleen(self, valeur, chemin):
        if not isinstance(valeur, bool):
            self.erreur(chemin, "true ou false est attendu, sans guillemets.")
            return False
        return valeur

    def unique(self, valeur, chemin, vus):
        if valeur is not None and valeur in vus:
            self.erreur(chemin, f"{_citer(valeur)} est déjà utilisé.")
        vus.add(valeur)

    # --- Sections -------------------------------------------------------------

    def configuration(self, donnees):
        # Une section facultative vidée de ses lignes compte comme absente.
        donnees = self.section(
            donnees, "",
            ("alliance", "univers", "langue", "fuseau", "roles", "fonctions", "categories", "bot"),
            ("textes", "modules", "commandes")) or {}
        nom, tag = self.alliance(donnees.get("alliance", _ABSENT))
        univers = self.univers(donnees.get("univers", _ABSENT))
        langue = self.langue(donnees.get("langue", _ABSENT))
        fuseau = self.fuseau(donnees.get("fuseau", _ABSENT))
        roles = self.roles(donnees.get("roles", _ABSENT))
        fonctions = self.fonctions(donnees.get("fonctions", _ABSENT), [r.cle for r in roles])
        categories = self.categories(donnees.get("categories", _ABSENT), fonctions, roles, tag)
        salons = {s.nom: s for c in categories for s in c.salons}
        bot = self.bot(donnees.get("bot", _ABSENT), salons, fonctions)
        textes = self.textes(donnees.get("textes") or {})
        modules = self.modules(donnees.get("modules") or {}, salons, fonctions)
        commandes = self.commandes(donnees.get("commandes") or {})
        if fonctions and roles:
            # Discord refuse deux choix du même nom dans une commande.
            libelles = {r.nom for r in roles if r.cle in fonctions.specialites}
            for cle in ("specialite_aucune", "specialite_toutes"):
                self.unique(textes.get(cle), f"textes.{cle}", libelles)
        if self.erreurs:
            raise ErreurConfiguration(self.erreurs)
        return Configuration(nom, tag, univers, langue, fuseau, roles, fonctions,
                             categories, bot, textes, modules, commandes)

    def alliance(self, valeur):
        if valeur is _ABSENT or (valeur := self.section(valeur, "alliance", ("nom", "tag"))) is None:
            return None, None
        nom = self.nom(valeur.get("nom", _ABSENT), "alliance.nom")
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
            # « localtime » ou « Factory » existent, mais dépendent de la machine.
            try:
                if valeur != "UTC" and "/" not in valeur:
                    raise ValueError
                zoneinfo.ZoneInfo(valeur)
            except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
                self.erreur("fuseau", "fuseau inconnu. Exemple : \"Europe/Paris\".")
        return valeur

    def roles(self, valeur):
        roles, cles, noms = [], set(), set()
        bruts = self.liste(valeur, "roles")
        if len(bruts) > MAX_ROLES:
            self.erreur("roles", f"{MAX_ROLES} rôles au plus.")
        for i, brut in enumerate(bruts):
            chemin = f"roles[{i}]"
            brut = self.section(brut, chemin, ("cle", "nom", "couleur"))
            if brut is None:
                continue
            cle = self.nom(brut.get("cle", _ABSENT), f"{chemin}.cle")
            nom = self.nom(brut.get("nom", _ABSENT), f"{chemin}.nom")
            if nom and nom.lstrip("@").casefold() in (TOUS, "here"):
                # Une recherche par nom trouverait le rôle de tous les membres.
                self.erreur(f"{chemin}.nom", f"{_citer(nom)} est réservé par Discord.")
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
        lu = "la valeur est vide" if valeur is None else f"{_citer(valeur)} n'est pas une couleur"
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
        if trouves["alerte"] is not None and trouves["alerte"] in (trouves["candidat"], trouves["invite"]):
            self.erreur("fonctions.alerte", "ce rôle ne voit pas le salon d'alerte.")
        specialites = []
        bruts = self.liste(valeur.get("specialites"), "fonctions.specialites", vide_permise=True)
        if len(bruts) > MAX_SPECIALITES:
            self.erreur("fonctions.specialites", f"{MAX_SPECIALITES} spécialités au plus.")
        for i, brut in enumerate(bruts):
            chemin = f"fonctions.specialites[{i}]"
            cle = self.role_connu(brut, chemin, cles)
            if cle is None:
                continue
            if cle in vus:
                self.erreur(chemin, f"{_citer(cle)} a déjà une autre fonction.")
            if cle in specialites:
                self.erreur(chemin, f"{_citer(cle)} est déjà dans la liste.")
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
                self.erreur(chemin, f"le rôle {_citer(cle)} n'existe pas dans « roles ».")
            return None
        return cle

    def categories(self, valeur, fonctions, roles, tag):
        categories, noms, noms_salons = [], set(), set()
        for i, brut in enumerate(self.liste(valeur, "categories")):
            chemin = f"categories[{i}]"
            brut = self.section(brut, chemin, ("nom", "salons"))
            if brut is None:
                continue
            nom = self.nom(brut.get("nom", _ABSENT), f"{chemin}.nom")
            self.unique(nom, f"{chemin}.nom", noms)
            bruts = self.liste(brut.get("salons", _ABSENT), f"{chemin}.salons")
            if len(bruts) > MAX_SALONS_PAR_CATEGORIE:
                self.erreur(f"{chemin}.salons", f"{MAX_SALONS_PAR_CATEGORIE} salons au plus par catégorie.")
            salons = [self.salon(s, f"{chemin}.salons[{j}]", fonctions, roles, tag, noms_salons)
                      for j, s in enumerate(bruts)]
            categories.append(Categorie(nom, tuple(s for s in salons if s)))
        if len(categories) + sum(len(c.salons) for c in categories) > MAX_SALONS:
            self.erreur("categories", f"{MAX_SALONS} salons au plus sur un serveur, catégories comprises.")
        return tuple(categories)

    def salon(self, brut, chemin, fonctions, roles, tag, noms):
        brut = self.section(brut, chemin, ("nom", "type", "acces"), ("sujet", "lecture_seule", "guide"))
        if brut is None:
            return None
        nom = self.nom(brut.get("nom", _ABSENT), f"{chemin}.nom")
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
        sujet = self.texte(brut.get("sujet") or _ABSENT, f"{chemin}.sujet", MAX_SUJET)
        guide = brut.get("guide")
        guide = self.texte(_ABSENT if guide is None else guide, f"{chemin}.guide")
        lecture_seule = brut.get("lecture_seule")
        if guide and nom and tag and len(texte_guide(tag, nom, guide)) > MAX_MESSAGE:
            self.erreur(f"{chemin}.guide", f"{MAX_MESSAGE} caractères au plus, marqueur du bot compris.")
        return Salon(nom, type_, sujet or "",
                     self.acces(brut.get("acces", _ABSENT), f"{chemin}.acces", fonctions, roles),
                     lecture_seule is not None and self.booleen(lecture_seule, f"{chemin}.lecture_seule"),
                     guide)

    def nom_salon_texte(self, nom, chemin):
        # Discord réécrit ces noms ; une relance ne retrouverait plus le salon.
        attendu = _PONCTUATION_REFUSEE.sub("", re.sub(r"\s+", "-", nom.lower()))
        attendu = re.sub(r"-{2,}", "-", attendu).strip("-")
        if not attendu:
            self.erreur(chemin, "utilisez des lettres ou des chiffres.")
        elif nom != attendu:
            self.erreur(chemin, f"Discord transformerait ce nom. Écrivez {_citer(attendu)}.")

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
        invitation = salons.get(trouves["salon_invitation"])
        if invitation and fonctions and not {TOUS, fonctions.candidat} & set(invitation.roles_acces):
            self.erreur("bot.salon_invitation", "un arrivant ne verrait pas ce salon. "
                        "Choisissez un salon ouvert à « tous » ou « candidat ».")
        self.reserve_aux_membres(trouves["salon_alerte"], "bot.salon_alerte", salons, fonctions)
        bruts = self.liste(valeur.get("salons_webhooks"), "bot.salons_webhooks", vide_permise=True)
        webhooks = []
        for i, brut in enumerate(bruts):
            chemin = f"bot.salons_webhooks[{i}]"
            nom = self.salon_texte(brut, chemin, salons)
            self.reserve_aux_membres(nom, chemin, salons, fonctions)
            if nom and nom in webhooks:
                self.erreur(chemin, f"{_citer(nom)} est déjà dans la liste.")
            webhooks.append(nom)
        return Bot(**trouves, salons_webhooks=tuple(webhooks))

    def salon_texte(self, valeur, chemin, salons):
        nom = self.texte(valeur, chemin)
        if nom is None:
            return None
        if nom not in salons:
            if salons:  # sinon l'erreur utile est déjà sur « categories »
                self.erreur(chemin, f"le salon {_citer(nom)} n'existe pas dans « categories ».")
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
            cle: self.texte(v, f"textes.{cle}", _MAX_TEXTES.get(cle, MAX_MESSAGE))
            for cle, v in valeur.items() if cle in TEXTES_PAR_DEFAUT}

    def commandes(self, valeur):
        valeur = self.section(valeur, "commandes", (), COMMANDES) or {}
        noms, vus = {}, set()
        for fonction in COMMANDES:
            chemin = f"commandes.{fonction}"
            nom = self.texte(valeur.get(fonction, fonction), chemin)
            if nom and (not re.fullmatch(r"[-_\w]{1,32}", nom) or nom != nom.lower()):
                self.erreur(chemin, "32 caractères au plus, en minuscules, sans espace ni « / ».")
            self.unique(nom, chemin, vus)
            noms[fonction] = nom
        return noms

    def modules(self, valeur, salons, fonctions):
        valeur = self.section(valeur, "modules", (), tuple(MODULES)) or {}
        return {nom: self.module(nom, brut, salons, fonctions)
                for nom, brut in valeur.items() if nom in MODULES}

    def module(self, nom, brut, salons, fonctions):
        chemin = f"modules.{nom}"
        brut = self.section(brut, chemin, ("actif",), MODULES[nom])
        if brut is None:
            return {}
        # Un module inactif peut omettre ses réglages, mais pas en écrire de faux.
        actif = self.booleen(brut.get("actif", False), f"{chemin}.actif")
        if actif and nom in ("classement", "operations") and "salon" not in brut:
            self.erreur(f"{chemin}.salon", "champ obligatoire.")
        if "salon" in brut:
            salon = self.salon_texte(brut["salon"], f"{chemin}.salon", salons)
            if nom in MODULES_AVEC_COORDONNEES:
                self.reserve_aux_membres(salon, f"{chemin}.salon", salons, fonctions)
        if nom == "classement" and (actif or "heure" in brut):
            heure = brut.get("heure")
            if not isinstance(heure, str) or not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", heure):
                self.erreur(f"{chemin}.heure", "attendu : \"08:00\", entre guillemets.")
        protegees = f"{chemin}.alliances_protegees"
        for i, tag in enumerate(self.liste(brut.get("alliances_protegees"), protegees, vide_permise=True)):
            self.texte(tag, f"{protegees}[{i}]")
        return dict(brut)
