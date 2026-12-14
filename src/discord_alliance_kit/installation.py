"""Installation de la structure sur un serveur Discord.

`controler` lit le serveur et refuse ce qui poserait problème, sans rien écrire.
`installer` écrit ensuite seulement ce qui diffère : une relance est sans effet,
et une installation interrompue reprend où elle en était. Rien n'est supprimé.
"""

import datetime
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import discord

from .configuration import MAX_ROLES, MAX_SALONS, MAX_SALONS_PAR_CATEGORIE, Configuration
from .permissions import (
    DROITS_RETIRES_A_TOUS, NOMS_DISCORD, TOUS, acces_bot_categorie, acces_bot_salon, droits_bot,
    droits_categorie, droits_role, droits_salon)
from .plan import rendre_guide

MOTIF = "Installation discord-alliance-kit"  # affiché dans le journal d'audit de Discord
NOM_WEBHOOK = "Relais de l'alliance"
DUREE_INVITATION = 86400  # 24 heures
_TROP_D_EPINGLES = 30003


class ErreurInstallation(Exception):
    """Installation impossible ; le message dit quoi corriger."""


@dataclass(frozen=True)
class Options:
    webhooks: bool = False
    icone: bytes | None = None


@dataclass
class Structure:
    """Ce que le kit a trouvé ou créé sur le serveur."""

    role_bot: discord.Role
    roles: dict[str, discord.Role] = field(default_factory=dict)
    categories: dict[str, discord.CategoryChannel] = field(default_factory=dict)
    salons: dict[str, discord.TextChannel | discord.VoiceChannel] = field(default_factory=dict)


@dataclass
class Controle:
    serveur: discord.Guild
    config: Configuration
    options: Options
    administrateur: bool
    structure: Structure
    avertissements: list[str]


# --- lecture -----------------------------------------------------------------

async def lire_structure(serveur: discord.Guild, config: Configuration) -> Structure:
    """Structure complète, pour le bot permanent. Ne modifie rien."""
    structure, _ = await _lire(serveur, config)
    manquants = _manquants(config, structure)
    if manquants:
        raise ErreurInstallation(
            f"Introuvable sur le serveur : {', '.join(manquants)}. Lancez --installer, "
            "ou rendez au rôle du bot l'accès à ces salons.")
    return structure


async def _lire(serveur, config):
    roles = await serveur.fetch_roles()
    salons = await serveur.fetch_channels()
    role_bot = next((r for r in roles if r.tags and r.tags.bot_id == serveur.me.id), None)
    if role_bot is None:
        raise ErreurInstallation(
            "Le bot n'a pas de rôle à son nom. Retirez-le du serveur, puis réinvitez-le "
            "avec l'adresse donnée par --lien-bot.")
    structure = Structure(role_bot)
    for role in config.roles:
        trouve = _unique((r for r in roles if not r.is_default()), role.nom, "le rôle")
        if trouve:
            structure.roles[role.cle] = trouve
    for categorie in config.categories:
        trouvee = _unique((s for s in salons if isinstance(s, discord.CategoryChannel)), categorie.nom, "la catégorie")
        if trouvee is None:
            continue
        structure.categories[categorie.nom] = trouvee
        for salon in categorie.salons:
            trouve = _unique((s for s in salons if s.category_id == trouvee.id and isinstance(s, _classe(salon))),
                             salon.nom, "le salon")
            if trouve:
                structure.salons[salon.nom] = trouve
    return structure, (roles, salons)


def _classe(salon):
    return discord.VoiceChannel if salon.vocal else discord.TextChannel


def _unique(elements, nom, nature):
    trouves = [e for e in elements if e.name == nom]
    if len(trouves) > 1:
        raise ErreurInstallation(f"{nature.capitalize()} « {nom} » existe en double. Renommez ou supprimez "
                                 "l'exemplaire en trop, puis relancez.")
    return trouves[0] if trouves else None


def _manquants(config, structure):
    return ([f"rôle « {r.nom} »" for r in config.roles if r.cle not in structure.roles]
            + [f"catégorie « {c.nom} »" for c in config.categories if c.nom not in structure.categories]
            + [f"salon « {s.nom} »" for c in config.categories for s in c.salons if s.nom not in structure.salons])


# --- droits attendus -----------------------------------------------------------

def _acces(structure, serveur, droits, bot):
    cibles = {serveur.default_role if cle == TOUS else structure.roles[cle]: d for cle, d in droits.items()}
    cibles[structure.role_bot] = bot
    return {cible: discord.PermissionOverwrite(**d) for cible, d in cibles.items()}


def _paires(acces):
    """Forme comparable : une règle vide ne compte pas, une cible vaut par son identifiant."""
    paires = {cible.id: tuple(p.value for p in regle.pair()) for cible, regle in acces.items()}
    return {cible: paire for cible, paire in paires.items() if any(paire)}


def _acces_categorie(c: Controle, categorie):
    return _acces(c.structure, c.serveur, droits_categorie(c.config, categorie), acces_bot_categorie(categorie))


def _acces_salon(c: Controle, salon):
    return _acces(c.structure, c.serveur, droits_salon(c.config, salon), acces_bot_salon(c.config, salon))


def _noms(droits):
    return ", ".join(f"« {nom} »" for nom in sorted(NOMS_DISCORD.get(d, d) for d in droits))


# --- contrôles -----------------------------------------------------------------

async def controler(serveur: discord.Guild, config: Configuration, options: Options = Options()) -> Controle:
    """Vérifie tout ce qui peut l'être avant la première écriture."""
    structure, (roles, salons) = await _lire(serveur, config)
    portes = {r.id for r in serveur.me.roles} - {serveur.default_role.id}
    # Sans les droits de @everyone : l'installation en retire une partie.
    droits = discord.Permissions.none()
    for role in roles:
        if role.id in portes:
            droits |= role.permissions
    administrateur = droits.administrator
    if not administrateur:
        manquants = {d for d in droits_bot(config, options.webhooks).installation if not getattr(droits, d)}
        if manquants:
            raise ErreurInstallation(
                f"Il manque des permissions au rôle « {structure.role_bot.name} » du bot : {_noms(manquants)}. "
                "Cochez-les dans Paramètres du serveur > Rôles, ou réinvitez le bot avec l'adresse "
                f"donnée par --lien-bot{' avec --webhooks' if options.webhooks else ''}.")
    sommet = max(r for r in roles if r.id in portes)
    for role in structure.roles.values():
        if role.managed:
            raise ErreurInstallation(f"Le rôle « {role.name} » appartient à une autre application. "
                                     "Choisissez un autre nom dans la configuration.")
        if role >= sommet:
            raise ErreurInstallation(
                f"Le bot ne peut pas gérer le rôle « {role.name} ». Dans Paramètres du serveur > Rôles, "
                f"faites glisser « {sommet.name} » au-dessus de « {role.name} », puis relancez.")
    _controler_limites(config, structure, roles, serveur, salons)

    controle = Controle(serveur, config, options, administrateur, structure, [])
    avertir = controle.avertissements.append
    # Le bot ne peut pas lire ces salons : l'un d'eux porte peut-être un nom du kit.
    invisibles = {s.id for s in serveur.channels} - {s.id for s in salons}
    if invisibles:
        combien = f"{len(invisibles)} salon(s) ou catégorie(s) invisible(s) pour le bot"
        if _manquants(config, structure):
            raise ErreurInstallation(
                f"{combien}. Le kit risquerait d'y créer un doublon. Donnez au rôle « {structure.role_bot.name} » "
                "la permission « Voir le salon » sur chacun, le temps de l'installation, puis relancez.")
        avertir(f"{combien} : le kit n'y touche pas.")
    _controler_roles_existants(controle, avertir)
    _signaler_les_ecarts(controle, salons, avertir)
    if config.fonctions.candidat not in structure.roles and (serveur.member_count or 0) > 2:
        nom = next(r.nom for r in config.roles if r.cle == config.fonctions.candidat)
        avertir(f"Au démarrage du bot permanent, chaque membre sans rôle de l'alliance recevra « {nom} ». "
                "Donnez d'abord leur rôle à vos membres actuels, dans Discord.")
    direction = structure.roles.get(config.fonctions.direction)
    if not administrateur and not (direction and direction.permissions.administrator):
        nom = next(r.nom for r in config.roles if r.cle == config.fonctions.direction)
        avertir(f"Le rôle « {nom} » n'aura pas la permission « Administrateur » : le bot ne l'a pas et ne peut "
                "pas la donner. Cochez-la vous-même si vous le souhaitez ; le kit ne la retirera pas.")
    return controle


def _controler_limites(config, structure, roles, serveur, salons):
    if len(roles) + len(config.roles) - len(structure.roles) > MAX_ROLES:
        raise ErreurInstallation(f"Le serveur dépasserait {MAX_ROLES} rôles, la limite de Discord.")
    total = sum(1 + len(c.salons) for c in config.categories)
    a_creer = total - len(structure.categories) - len(structure.salons)
    existants = {s.id for s in serveur.channels} | {s.id for s in salons}
    if len(existants) + a_creer > MAX_SALONS:
        raise ErreurInstallation(f"Le serveur dépasserait {MAX_SALONS} salons, la limite de Discord.")
    for categorie in config.categories:
        trouvee = structure.categories.get(categorie.nom)
        presents = sum(1 for s in salons if trouvee and s.category_id == trouvee.id)
        nouveaux = sum(1 for s in categorie.salons if s.nom not in structure.salons)
        if presents + nouveaux > MAX_SALONS_PAR_CATEGORIE:
            raise ErreurInstallation(f"La catégorie « {categorie.nom} » dépasserait {MAX_SALONS_PAR_CATEGORIE} "
                                     "salons, la limite de Discord.")


def _controler_roles_existants(c: Controle, avertir):
    """Un rôle du même nom est repris par le kit, avec ses porteurs."""
    f, adoption = c.config.fonctions, not c.structure.categories
    for cle, role in c.structure.roles.items():
        actuels = {nom for nom, actif in role.permissions if actif}
        voulus = droits_role(c.config, cle, c.administrateur)
        if "administrator" in actuels and cle == f.direction:
            continue
        if "administrator" in actuels and not c.administrateur:
            raise ErreurInstallation(
                f"Le rôle « {role.name} » a la permission « Administrateur », que le bot ne peut pas modifier. "
                "Décochez-la dans Paramètres du serveur > Rôles, ou renommez ce rôle, puis relancez.")
        retires, ajoutes = actuels - voulus, voulus - actuels
        details = [f"{verbe} : {_noms(droits)}" for verbe, droits in (("retirés", retires), ("ajoutés", ajoutes))
                   if droits]
        if details:
            avertir(f"Les droits du rôle existant « {role.name} » seront remplacés ({' ; '.join(details)}).")
        if cle in f.interne and (adoption or ajoutes):
            acces = "du staff" if cle in f.staff else "de l'alliance"
            avertir(f"Le rôle « {role.name} » existe déjà : tous ses porteurs actuels auront les accès {acces}. "
                    "Vérifiez la liste dans Paramètres du serveur > Rôles.")


def _exiger_la_gestion(c: Controle, salon, nature):
    droits = salon.permissions_for(c.serveur.me)
    manquants = {d for d in ("manage_channels", "manage_roles") if not getattr(droits, d)}
    if manquants:
        raise ErreurInstallation(
            f"Le bot ne peut pas modifier {nature} « {salon.name} » : il lui manque {_noms(manquants)} à cet endroit. "
            f"Dans ses permissions, autorisez au rôle « {c.structure.role_bot.name} » « Voir le salon », "
            "« Se connecter » s'il est vocal, et retirez tout refus, puis relancez.")


def _signaler_les_ecarts(c: Controle, salons, avertir):
    s = c.structure
    du_kit = {salon.id for salon in s.salons.values()}
    complets = len(s.roles) == len(c.config.roles)
    for categorie in c.config.categories:
        trouvee = s.categories.get(categorie.nom)
        if trouvee and not (complets and _paires(trouvee.overwrites) == _paires(_acces_categorie(c, categorie))):
            _exiger_la_gestion(c, trouvee, "la catégorie")
            for salon in salons:
                if (salon.category_id == trouvee.id and salon.id not in du_kit
                        and _paires(salon.overwrites) == _paires(trouvee.overwrites)):
                    avertir(f"Le salon « {salon.name} » est synchronisé avec la catégorie « {categorie.nom} » : "
                            "Discord lui donnera les nouveaux accès de la catégorie.")
        for salon in categorie.salons:
            existant = s.salons.get(salon.nom)
            if existant is None:
                if any(autre.name == salon.nom and isinstance(autre, _classe(salon)) for autre in salons):
                    avertir(f"Un salon « {salon.nom} » existe hors de la catégorie « {categorie.nom} ». "
                            "Il reste tel quel, et le kit en crée un autre.")
            elif not (complets and _paires(existant.overwrites) == _paires(_acces_salon(c, salon))):
                _exiger_la_gestion(c, existant, "le salon")
                avertir(f"Les accès du salon « {salon.nom} » seront remplacés par ceux de la configuration.")


# --- écriture ------------------------------------------------------------------

async def installer(c: Controle, afficher: Callable[[str], None] = print,
                    pause: Callable[[], Awaitable[None]] | None = None) -> Structure:
    """`pause` laisse le temps de donner les rôles dans Discord, avant que les salons ne se ferment."""
    a_donner = not c.structure.categories or len(c.structure.roles) < len(c.config.roles)
    await _regler_serveur(c)
    await _regler_roles(c)
    afficher(f"Rôles prêts : {len(c.structure.roles)}.")
    if pause and a_donner:
        await pause()
        c.structure, _ = await _lire(c.serveur, c.config)
        perdus = [r.nom for r in c.config.roles if r.cle not in c.structure.roles]
        if perdus:
            raise ErreurInstallation(f"Rôle supprimé ou renommé pendant la pause : {', '.join(perdus)}. Relancez.")
    await _regler_salons(c)
    await _relire_les_acces(c)
    afficher(f"Salons prêts et accès vérifiés : {len(c.structure.salons)}.")
    for categorie in c.config.categories:
        for salon in categorie.salons:
            guide = rendre_guide(c.config, salon)
            if guide:
                await _publier_guide(c, salon, guide, afficher)
    await _preparer_invitation(c, afficher)
    if c.options.webhooks:
        await _preparer_webhooks(c, afficher)
    afficher("Installation terminée. Rien n'a été supprimé.")
    return c.structure


async def _regler_serveur(c):
    champs = {}
    if c.serveur.name != c.config.nom_serveur:
        champs["name"] = c.config.nom_serveur
    if c.serveur.verification_level < discord.VerificationLevel.medium:
        champs["verification_level"] = discord.VerificationLevel.medium
    if c.options.icone:
        champs["icon"] = c.options.icone
    if champs:
        await c.serveur.edit(**champs, reason=MOTIF)


async def _regler_roles(c):
    serveur, config, roles = c.serveur, c.config, c.structure.roles
    tous = next(r for r in await serveur.fetch_roles() if r.is_default())
    retires = discord.Permissions(**dict.fromkeys(DROITS_RETIRES_A_TOUS, True))
    gardes = discord.Permissions(tous.permissions.value & ~retires.value)
    if gardes != tous.permissions:
        await tous.edit(permissions=gardes, reason=MOTIF)

    separes = (config.fonctions.membre, *config.fonctions.staff)  # affichés à part dans la liste des membres
    # Du plus haut au plus bas : Discord place chaque nouveau rôle tout en bas.
    for role in reversed(config.roles):
        droits = droits_role(config, role.cle, c.administrateur)
        voulu = {"permissions": discord.Permissions(**dict.fromkeys(droits, True)),
                 "colour": discord.Colour(role.couleur), "hoist": role.cle in separes, "mentionable": False}
        existant = roles.get(role.cle)
        if existant is None:
            roles[role.cle] = await serveur.create_role(name=role.nom, **voulu, reason=MOTIF)
            _verifier_nom(roles[role.cle], role.nom)
            continue
        if existant.permissions.administrator and role.cle == config.fonctions.direction:
            del voulu["permissions"]  # cochée par le propriétaire, ou déjà conforme
        ecarts = {champ: valeur for champ, valeur in voulu.items() if getattr(existant, champ) != valeur}
        if ecarts:
            await existant.edit(**ecarts, reason=MOTIF)
    await _ordonner_roles(c)


async def _ordonner_roles(c):
    cles = [r.cle for r in c.config.roles]
    presents = {r.id: r for r in await c.serveur.fetch_roles()}
    c.structure.roles = {cle: presents[c.structure.roles[cle].id] for cle in cles}
    roles = c.structure.roles
    if _dans_l_ordre(roles, cles):
        return
    # Les rôles du kit échangent leurs places ; l'ordre des autres ne change pas.
    sommet = max(presents[r.id] for r in c.serveur.me.roles if r.id in presents)
    dessous = sorted(r for r in presents.values() if not r.is_default() and r < sommet)
    du_kit = {r.id for r in roles.values()}
    suivants = iter(roles[cle] for cle in cles)
    ordre = [next(suivants) if r.id in du_kit else r for r in dessous]
    try:
        await c.serveur.edit_role_positions({r: i for i, r in enumerate(ordre, 1)}, reason=MOTIF)
    except discord.Forbidden:
        pass  # la relecture ci-dessous décide
    presents = {r.id: r for r in await c.serveur.fetch_roles()}
    c.structure.roles = {cle: presents[roles[cle].id] for cle in cles}
    if not _dans_l_ordre(c.structure.roles, cles):
        noms = " > ".join(r.nom for r in reversed(c.config.roles))
        raise ErreurInstallation("Discord a refusé l'ordre des rôles. Dans Paramètres du serveur > Rôles, placez le "
                                 f"rôle du bot en haut, puis les autres dans cet ordre : {noms}. Relancez ensuite.")


def _dans_l_ordre(roles, cles):
    return all(roles[bas] < roles[haut] for bas, haut in zip(cles, cles[1:]))


def _verifier_nom(cree, voulu):
    # Sinon, chaque relance ne le retrouverait pas et en créerait un autre.
    if cree.name != voulu:
        raise ErreurInstallation(f"Discord a enregistré « {cree.name} » au lieu de « {voulu} ». Écrivez ce nom "
                                 "dans la configuration, puis relancez.")


async def _regler_salons(c):
    serveur, structure = c.serveur, c.structure
    for categorie in c.config.categories:
        acces = _acces_categorie(c, categorie)
        parent = structure.categories.get(categorie.nom)
        if parent is None:
            parent = await serveur.create_category(categorie.nom, overwrites=acces, reason=MOTIF)
            _verifier_nom(parent, categorie.nom)
            structure.categories[categorie.nom] = parent
        elif _paires(parent.overwrites) != _paires(acces):
            await parent.edit(overwrites=acces, reason=MOTIF)
            # Discord vient peut-être de changer aussi les salons synchronisés : on les relit.
            c.structure, _ = await _lire(serveur, c.config)
            structure = c.structure
        for salon in categorie.salons:
            acces = _acces_salon(c, salon)
            existant = structure.salons.get(salon.nom)
            sujet = {} if salon.vocal else {"topic": salon.sujet or ""}
            if existant is None:
                creer = serveur.create_voice_channel if salon.vocal else serveur.create_text_channel
                structure.salons[salon.nom] = await creer(
                    salon.nom, category=parent, overwrites=acces, **sujet, reason=MOTIF)
                _verifier_nom(structure.salons[salon.nom], salon.nom)
                continue
            ecarts = {}
            if _paires(existant.overwrites) != _paires(acces):
                ecarts["overwrites"] = acces
            if sujet and (existant.topic or "") != sujet["topic"]:
                ecarts |= sujet
            if ecarts:
                await existant.edit(**ecarts, reason=MOTIF)


async def _relire_les_acces(c):
    """Aucun guide n'est publié tant que Discord ne rend pas exactement les accès voulus."""
    c.structure, _ = await _lire(c.serveur, c.config)
    manquants = _manquants(c.config, c.structure)
    if manquants:
        raise ErreurInstallation(f"Introuvable après l'installation : {', '.join(manquants)}. Relancez.")
    ecarts = []
    for categorie in c.config.categories:
        if _paires(c.structure.categories[categorie.nom].overwrites) != _paires(_acces_categorie(c, categorie)):
            ecarts.append(categorie.nom)
        ecarts += [s.nom for s in categorie.salons
                   if _paires(c.structure.salons[s.nom].overwrites) != _paires(_acces_salon(c, s))]
    if ecarts:
        raise ErreurInstallation(f"Accès inattendus après l'installation : {', '.join(ecarts)}. "
                                 "Vérifiez-les avant d'ouvrir le serveur, puis relancez.")


async def _publier_guide(c, salon, texte, afficher):
    lieu = c.structure.salons[salon.nom]
    marqueur = f":guide:{salon.nom}]"  # sans le tag : un guide survit à un changement de tag

    def est_le_guide(message):
        return message.author.id == c.serveur.me.id and message.content.endswith(marqueur)
    message = await discord.utils.find(est_le_guide, lieu.pins(limit=None))
    if message is None:  # désépinglé, ou installation coupée avant l'épinglage
        message = await discord.utils.find(est_le_guide, lieu.history(limit=None, oldest_first=True))
    if message is None:
        message = await lieu.send(texte, allowed_mentions=discord.AllowedMentions.none())
    elif message.content != texte:
        await message.edit(content=texte, allowed_mentions=discord.AllowedMentions.none())
    if not message.pinned:
        try:
            await message.pin(reason=MOTIF)
        except discord.HTTPException as exc:
            if exc.code != _TROP_D_EPINGLES:
                raise
            afficher(f"Attention : « {salon.nom} » a déjà 250 messages épinglés, le guide n'a pas pu être épinglé.")


async def _preparer_invitation(c, afficher):
    lieu = c.structure.salons[c.config.bot.salon_invitation]
    existantes = await c.serveur.invites()
    if any(i.max_age == 0 and i.max_uses == 0 for i in existantes):
        afficher("Attention : le serveur a des invitations sans limite. Révoquez-les si elles ne servent plus.")
    # Reprise seulement si elle est encore valable presque toute la durée annoncée.
    limite = discord.utils.utcnow() + datetime.timedelta(seconds=DUREE_INVITATION - 3600)
    invitation = next((
        i for i in existantes
        if i.channel and i.channel.id == lieu.id and i.inviter and i.inviter.id == c.serveur.me.id
        and i.max_age == DUREE_INVITATION and i.max_uses == 1 and i.uses == 0
        and (i.expires_at is None or i.expires_at > limite)), None)
    if invitation is None:
        invitation = await creer_invitation(lieu, MOTIF)
    afficher(f"Invitation privée (24 heures, une seule personne) : {invitation.url}")


async def creer_invitation(salon, motif: str) -> discord.Invite:
    return await salon.create_invite(max_age=DUREE_INVITATION, max_uses=1, unique=True, reason=motif)


async def _preparer_webhooks(c, afficher):
    for nom in c.config.bot.salons_webhooks:
        salon = c.structure.salons[nom]
        webhook = next((w for w in await salon.webhooks()
                        if w.token and w.user and w.user.id == c.serveur.me.id and w.name == NOM_WEBHOOK), None)
        if webhook is None:
            webhook = await salon.create_webhook(name=NOM_WEBHOOK, reason=MOTIF)
        afficher(f"Adresse SECRÈTE du webhook de « {nom} » : {webhook.url}")
    afficher("Ne publiez pas ces adresses : elles suffisent pour écrire dans ces salons.")
