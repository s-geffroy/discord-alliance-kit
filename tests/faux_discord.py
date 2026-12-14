"""Faux Discord : l'API HTTP simulée en mémoire, sous le vrai code de discord.py.

Il refuse ce que Discord refuse d'après sa documentation : droit absent,
hiérarchie des rôles, salon invisible, permission que le bot ne possède pas.
Les droits sont recalculés ici, sans utiliser ceux du kit ni de discord.py.
"""

import asyncio
import itertools
import re
from types import SimpleNamespace

import discord
from discord.webhook import async_

BOT, PROPRIETAIRE, SERVEUR = 900000000000000001, 900000000000000002, 900000000000000003
ROLE_BOT = 900000000000000004
DEBUT = discord.utils.time_snowflake(discord.utils.utcnow())


def bits(*noms):
    return discord.Permissions(**dict.fromkeys(noms, True)).value


ADMIN, VOIR, ECRIRE, CONNECTER = bits("administrator"), bits("view_channel"), bits("send_messages"), bits("connect")
TOUT = discord.Permissions.all().value
# Droits de @everyone sur un serveur neuf.
EVERYONE = bits("view_channel", "create_instant_invite", "send_messages", "embed_links", "attach_files",
                "read_message_history", "mention_everyone", "add_reactions", "connect", "speak",
                "use_voice_activation", "change_nickname", "use_application_commands", "create_public_threads",
                "create_private_threads", "send_messages_in_threads", "stream", "external_emojis")


class Coupure(Exception):
    """Panne simulée, juste après une écriture réussie."""


def _refus(statut, code, message):
    classe = {403: discord.Forbidden, 404: discord.NotFound}.get(statut, discord.HTTPException)
    return classe(SimpleNamespace(status=statut, reason=message), {"code": code, "message": message})


class FauxDiscord:
    def __init__(self, droits_bot=ADMIN, everyone=EVERYONE):
        self._ids = itertools.count(DEBUT, 1 << 22)
        self.serveur = {"name": "Serveur neuf", "verification_level": 0, "icon": None, "mfa_level": 0}
        self.roles = {
            SERVEUR: self._role(SERVEUR, "@everyone", 0, everyone),
            ROLE_BOT: self._role(ROLE_BOT, "Kit", 1, droits_bot, managed=True, tags={"bot_id": str(BOT)}),
        }
        self.salons, self.messages, self.epingles = {}, {}, {}
        self.invitations, self.webhooks, self.commandes = [], [], []
        self.membres = {}
        self.ajouter_membre(BOT, "kit", [ROLE_BOT], bot=True)
        self.ajouter_membre(PROPRIETAIRE, "proprietaire")
        self.ecritures = []  # (méthode, chemin, corps)
        self.reponses = []  # textes des réponses aux commandes
        self.panne_apres = None
        self.avant = {}  # (méthode, fin de chemin) -> coroutine jouée une fois avant la requête
        self.reecrire_nom = lambda nom: nom
        self.client = None

    # --- préparation -------------------------------------------------------

    def nouvel_id(self):
        return next(self._ids)

    @staticmethod
    def _role(ident, nom, position, droits, **autres):
        return {"id": str(ident), "name": nom, "position": position, "permissions": str(droits),
                "color": 0, "colors": {"primary_color": 0, "secondary_color": None, "tertiary_color": None},
                "hoist": False, "mentionable": False, "managed": False, "flags": 0} | autres

    def ajouter_role(self, nom, position=1, droits=0, **autres):
        ident = self.nouvel_id()
        for role in self.roles.values():
            if role["position"] >= position:
                role["position"] += 1
        self.roles[ident] = self._role(ident, nom, position, droits, **autres)
        return ident

    def ajouter_salon(self, nom, type_=0, parent=None, acces=None, sujet=None):
        """`acces` : {identifiant de rôle: (bits autorisés, bits refusés)}."""
        ident = self.nouvel_id()
        self.salons[ident] = {
            "id": str(ident), "type": type_, "name": nom, "position": len(self.salons), "topic": sujet,
            "parent_id": parent and str(parent), "guild_id": str(SERVEUR), "nsfw": False, "bitrate": 64000,
            "user_limit": 0, "permission_overwrites": [
                {"id": str(r), "type": 0, "allow": str(a), "deny": str(d)} for r, (a, d) in (acces or {}).items()]}
        self.messages[ident], self.epingles[ident] = [], []
        return ident

    def ajouter_membre(self, ident, nom, roles=(), bot=False):
        self.membres[ident] = {
            "user": {"id": str(ident), "username": nom, "discriminator": "0", "avatar": None,
                     "global_name": None, "bot": bot},
            "roles": [str(r) for r in roles], "joined_at": "2026-01-01T00:00:00+00:00", "deaf": False,
            "mute": False, "flags": 0, "nick": None, "avatar": None}
        return ident

    def ajouter_message(self, salon, auteur, contenu):
        ident = self.nouvel_id()
        self.messages[salon].append({
            "id": str(ident), "channel_id": str(salon), "author": self.membres[auteur]["user"],
            "content": contenu, "timestamp": "2026-01-01T00:00:00+00:00", "edited_timestamp": None, "tts": False,
            "mention_everyone": False, "mentions": [], "mention_roles": [], "attachments": [], "embeds": [],
            "pinned": False, "type": 0, "allowed_mentions": None})
        return self.messages[salon][-1]

    async def connecter(self, client):
        """Donne au client l'état qu'il aurait après sa connexion à la Gateway."""
        self.client = client
        await client._async_setup_hook()
        etat = client._connection
        etat.user = discord.ClientUser(state=etat, data=self.membres[BOT]["user"])
        etat.application_id = BOT
        client.http.request = self.requete
        caches = [s if self._droits(i) & VOIR else {**s, "name": "___hidden___"} for i, s in self.salons.items()]
        etat.parse_guild_create({
            "id": str(SERVEUR), **self.serveur, "owner_id": str(PROPRIETAIRE), "roles": list(self.roles.values()),
            "channels": caches, "members": list(self.membres.values()), "member_count": len(self.membres),
            "emojis": [], "stickers": [], "features": [], "premium_tier": 0, "preferred_locale": "fr",
            "afk_timeout": 0, "default_message_notifications": 0, "explicit_content_filter": 0, "nsfw_level": 0,
            "system_channel_flags": 0, "threads": [], "voice_states": [], "presences": [], "stage_instances": [],
            "guild_scheduled_events": [], "soundboard_sounds": []})
        return client.get_guild(SERVEUR)

    # --- droits ------------------------------------------------------------

    def _droits(self, salon=None, membre=BOT):
        if membre == PROPRIETAIRE:
            return TOUT
        roles = [SERVEUR, *map(int, self.membres[membre]["roles"])]
        droits = 0
        for role in roles:
            droits |= int(self.roles[role]["permissions"])
        if droits & ADMIN:
            return TOUT
        if salon is None:
            return droits
        acces = {int(o["id"]): o for o in self.salons[salon]["permission_overwrites"]}
        if SERVEUR in acces:
            droits = droits & ~int(acces[SERVEUR]["deny"]) | int(acces[SERVEUR]["allow"])
        autorise = refuse = 0
        for role in roles[1:]:
            if role in acces:
                autorise |= int(acces[role]["allow"])
                refuse |= int(acces[role]["deny"])
        droits = droits & ~refuse | autorise
        if membre in acces:
            droits = droits & ~int(acces[membre]["deny"]) | int(acces[membre]["allow"])
        if not droits & VOIR:
            return 0
        if self.salons[salon]["type"] == 2 and not droits & CONNECTER:
            droits &= ~bits("manage_channels", "manage_roles")
        if self.salons[salon]["type"] == 0 and not droits & ECRIRE:
            droits &= ~bits("mention_everyone", "embed_links", "attach_files")
        return droits

    def _exiger(self, *noms, salon=None):
        droits = self._droits(salon)
        if salon is not None and not droits & VOIR:
            raise _refus(403, 50001, "Missing Access")
        for nom in noms:
            if not droits & bits(nom):
                raise _refus(403, 50013, f"Missing Permissions ({nom})")

    def _rang(self, ident):
        return self.roles[ident]["position"], -ident

    def _sommet(self, membre=BOT):
        return max([self._rang(int(r)) for r in self.membres[membre]["roles"]], default=(0, 0))

    def _exiger_rang(self, ident):
        if self._rang(ident) >= self._sommet():
            raise _refus(403, 50013, "Missing Permissions (hiérarchie)")

    def _exiger_possede(self, droits, message):
        if droits & ~self._droits():
            raise _refus(403, 50013, f"Missing Permissions ({message})")

    def _verifier_acces(self, nouveaux, anciens=()):
        avant = {o["id"]: int(o["allow"]) | int(o["deny"]) for o in anciens}
        for o in nouveaux:
            assert o["type"] == 0, "un rôle doit partir comme rôle"
            assert int(o["id"]) in self.roles, "rôle inconnu"
            regles = (int(o["allow"]) | int(o["deny"])) & ~avant.get(o["id"], 0)
            self._exiger_possede(regles, "droit de salon non possédé")
            if regles & bits("manage_roles") and not self._droits() & ADMIN:
                raise _refus(403, 50013, "Missing Permissions (manage_roles)")

    # --- requêtes ----------------------------------------------------------

    async def requete(self, route, *, files=None, form=None, json=None, params=None, reason=None, **_):
        await asyncio.sleep(0)
        if isinstance(json, dict) and "permission_overwrites" in json:  # Discord rend du texte
            json = {**json, "permission_overwrites": [
                {**o, "id": str(o["id"]), "allow": str(o["allow"]), "deny": str(o["deny"])}
                for o in json["permission_overwrites"]]}
        chemin = route.url.removeprefix(route.BASE)
        for methode, motif, fonction in _ROUTES:
            trouve = methode == route.method and re.fullmatch(motif, chemin)
            if trouve:
                break
        else:
            raise AssertionError(f"requête imprévue : {route.method} {chemin}")
        for cle, action in list(self.avant.items()):
            if cle[0] == route.method and re.search(cle[1], chemin):
                del self.avant[cle]
                await action()
        resultat = fonction(self, *(int(g) if g.isdigit() else g for g in trouve.groups()), json or params or {})
        if route.method != "GET":
            self.ecritures.append((route.method, chemin, json))
            if self.panne_apres is not None and len(self.ecritures) >= self.panne_apres:
                raise Coupure
        return resultat

    def _evenement(self, nom, donnees):
        getattr(self.client._connection, f"parse_{nom}")({"guild_id": str(SERVEUR), **donnees})

    def lire_roles(self, _, __):
        return [dict(r) for r in self.roles.values()]

    def creer_role(self, _, corps):
        self._exiger("manage_roles")
        self._exiger_possede(int(corps.get("permissions", 0)), "droit de rôle non possédé")
        if len(self.roles) >= 250:
            raise _refus(400, 30005, "Maximum number of guild roles reached (250)")
        nom = self.reecrire_nom(corps["name"])
        ident = self.ajouter_role(nom, 1)
        self._changer_role(ident, {**corps, "name": nom})
        self._evenement("guild_role_create", {"role": self.roles[ident]})
        self._diffuser_roles()
        return dict(self.roles[ident])

    def _changer_role(self, ident, corps):
        role = self.roles[ident]
        for cle in ("name", "permissions", "hoist", "mentionable"):
            if cle in corps:
                role[cle] = corps[cle]
        couleur = (corps.get("colors") or {}).get("primary_color", corps.get("color"))
        if couleur is not None:
            role["color"], role["colors"] = couleur, {**role["colors"], "primary_color": couleur}

    def _diffuser_roles(self):
        for role in self.roles.values():
            self._evenement("guild_role_update", {"role": role})

    def modifier_role(self, _, ident, corps):
        self._exiger("manage_roles")
        if ident != SERVEUR:
            self._exiger_rang(ident)
        if "permissions" in corps:
            ajoutes = int(corps["permissions"]) & ~int(self.roles[ident]["permissions"])
            self._exiger_possede(ajoutes, "droit de rôle non possédé")
            if int(self.roles[ident]["permissions"]) & ADMIN and not self._droits() & ADMIN:
                raise _refus(403, 50013, "Missing Permissions (rôle administrateur)")
        self._changer_role(ident, corps)
        self._diffuser_roles()
        return dict(self.roles[ident])

    def deplacer_roles(self, _, corps):
        self._exiger("manage_roles")
        sommet = self._sommet()[0]
        for entree in corps:
            self._exiger_rang(int(entree["id"]))
            if entree["position"] >= sommet:
                raise _refus(403, 50013, "Missing Permissions (position)")
        for entree in corps:
            self.roles[int(entree["id"])]["position"] = entree["position"]
        self._diffuser_roles()
        return self.lire_roles(None, None)

    def modifier_serveur(self, _, corps):
        self._exiger("manage_guild")
        self.serveur.update(corps)
        return {"id": str(SERVEUR), **self.serveur, "owner_id": str(PROPRIETAIRE), "roles": [], "emojis": [],
                "stickers": [], "features": [], "premium_tier": 0, "preferred_locale": "fr", "afk_timeout": 0,
                "default_message_notifications": 0, "explicit_content_filter": 0, "nsfw_level": 0,
                "system_channel_flags": 0}

    def lire_salons(self, _, __):
        return [dict(s) for i, s in self.salons.items() if self._droits(i) & VOIR]

    def creer_salon(self, _, corps):
        self._exiger("manage_channels")
        self._verifier_acces(corps.get("permission_overwrites", []))
        ident = self.ajouter_salon(self.reecrire_nom(corps["name"]), corps["type"], corps.get("parent_id"), sujet=corps.get("topic"))
        self.salons[ident]["permission_overwrites"] = corps.get("permission_overwrites", [])
        if self._droits(ident) & VOIR:
            self._evenement("channel_create", self.salons[ident])
        return dict(self.salons[ident])

    def modifier_salon(self, ident, corps):
        self._exiger("manage_channels", salon=ident)
        salon = self.salons[ident]
        if "permission_overwrites" in corps:
            self._exiger("manage_roles", salon=ident)
            anciens = salon["permission_overwrites"]
            self._verifier_acces(corps["permission_overwrites"], anciens)
            if salon["type"] == 4:  # les salons synchronisés suivent leur catégorie
                for enfant in self.salons.values():
                    if enfant["parent_id"] == str(ident) and enfant["permission_overwrites"] == anciens:
                        enfant["permission_overwrites"] = corps["permission_overwrites"]
                        self._evenement("channel_update", enfant)
        salon.update(corps)
        self._evenement("channel_update", salon)
        return dict(salon)

    def lire_messages(self, salon, params):
        self._exiger(salon=salon)
        if not self._droits(salon) & bits("read_message_history"):
            return []
        messages = self.messages[salon]
        if "before" in params:
            messages = [m for m in messages if int(m["id"]) < int(params["before"])]
        elif "after" in params:
            messages = [m for m in messages if int(m["id"]) > int(params["after"])]
            return [dict(m) for m in reversed(messages[:params["limit"]])]
        return [dict(m) for m in reversed(messages[-params["limit"]:])]

    def envoyer(self, salon, corps):
        if salon not in self.salons:
            raise _refus(404, 10003, "Unknown Channel")
        self._exiger("send_messages", salon=salon)
        assert len(corps["content"]) <= 2000
        message = self.ajouter_message(salon, BOT, corps["content"])
        message["allowed_mentions"] = corps.get("allowed_mentions")
        return dict(message)

    def _message(self, salon, ident):
        return next(m for m in self.messages[salon] if m["id"] == str(ident))

    def modifier_message(self, salon, ident, corps):
        self._exiger(salon=salon)
        message = self._message(salon, ident)
        assert message["author"]["id"] == str(BOT), "le bot ne modifie que ses messages"
        message["content"] = corps["content"]
        return dict(message)

    def lire_epingles(self, salon, params):
        self._exiger(salon=salon)
        if not self._droits(salon) & bits("read_message_history"):
            return {"items": [], "has_more": False}
        return {"items": [{"pinned_at": "2026-01-01T00:00:00+00:00", "message": dict(self._message(salon, i))}
                          for i in reversed(self.epingles[salon])], "has_more": False}

    def epingler(self, salon, ident, _):
        self._exiger("pin_messages", salon=salon)
        if len(self.epingles[salon]) >= 250:
            raise _refus(400, 30003, "Maximum number of pins reached for the channel (250)")
        self.epingles[salon].append(ident)
        self._message(salon, ident)["pinned"] = True

    def lire_invitations(self, _, __):
        self._exiger("manage_guild")
        return [dict(i) for i in self.invitations]

    def creer_invitation(self, salon, corps):
        if salon not in self.salons:
            raise _refus(404, 10003, "Unknown Channel")
        self._exiger("create_instant_invite", salon=salon)
        return dict(self.ajouter_invitation(salon, BOT, corps["max_age"], corps["max_uses"]))

    def ajouter_invitation(self, salon, auteur, duree, usages, utilisee=0):
        self.invitations.append({
            "code": f"code{len(self.invitations)}", "type": 0, "channel": {
                "id": str(salon), "name": self.salons[salon]["name"], "type": 0},
            "guild": {"id": str(SERVEUR), "name": self.serveur["name"], "features": [], "icon": None, "banner": None,
                      "splash": None, "description": None, "verification_level": 2, "vanity_url_code": None},
            "inviter": self.membres[auteur]["user"], "max_age": duree, "max_uses": usages, "uses": utilisee,
            "temporary": False, "created_at": "2026-01-01T00:00:00+00:00", "expires_at": None, "flags": 0})
        return self.invitations[-1]

    def lire_webhooks(self, salon, _):
        self._exiger("manage_webhooks", salon=salon)
        return [dict(w) for w in self.webhooks if w["channel_id"] == str(salon)]

    def creer_webhook(self, salon, corps):
        self._exiger("manage_webhooks", salon=salon)
        if "discord" in corps["name"].lower():
            raise _refus(400, 50035, "Username cannot contain \"discord\"")
        self.webhooks.append({
            "id": str(self.nouvel_id()), "type": 1, "channel_id": str(salon), "guild_id": str(SERVEUR),
            "name": corps["name"], "avatar": None, "token": f"secret{len(self.webhooks)}", "application_id": None,
            "user": self.membres[BOT]["user"]})
        return dict(self.webhooks[-1])

    def lire_membres(self, _, params):
        apres = int(params.get("after") or 0)
        return [dict(m) for i, m in sorted(self.membres.items()) if i > apres][:params["limit"]]

    def _changer_membre(self, ident, roles):
        self._exiger("manage_roles")
        if ident not in self.membres:
            raise _refus(404, 10007, "Unknown Member")
        actuels = {int(r) for r in self.membres[ident]["roles"]}
        for role in actuels ^ set(roles):
            if role not in self.roles:
                raise _refus(404, 10011, "Unknown Role")
            self._exiger_rang(role)
        self.membres[ident]["roles"] = [str(r) for r in roles]
        self._evenement("guild_member_update", self.membres[ident])
        return dict(self.membres[ident])

    def lire_membre(self, _, ident, __):
        if ident not in self.membres:
            raise _refus(404, 10007, "Unknown Member")
        return dict(self.membres[ident])

    def retirer_role(self, _, ident, role, __):
        self._changer_membre(ident, [int(r) for r in self.lire_membre(None, ident, None)["roles"] if int(r) != role])

    def modifier_membre(self, _, ident, corps):
        return self._changer_membre(ident, [int(r) for r in corps["roles"]])

    def donner_role(self, _, ident, role, __):
        actuels = [int(r) for r in self.membres[ident]["roles"]] if ident in self.membres else []
        self._changer_membre(ident, list(dict.fromkeys([*actuels, role])))

    def enregistrer_commandes(self, _, __, corps):
        self.commandes = [{"id": str(self.nouvel_id()), "application_id": str(BOT), "guild_id": str(SERVEUR),
                           "version": "1", "default_member_permissions": None, "type": 1, **c} for c in corps]
        return self.commandes

    # --- commandes envoyées par un membre ----------------------------------

    async def commander(self, nom, auteur, cible=None, serveur=SERVEUR, quand=0, **options):
        """Exécute une commande comme Discord la transmet ; rend les textes de réponse."""
        self.reponses = []
        ident = DEBUT + (int(quand * 1000) << 22)
        brutes, resolus = [], {}
        if cible is not None:
            brutes.append({"name": "joueur", "type": 6, "value": str(cible)})
            membre = self.membres.get(cible) or {"user": {
                "id": str(cible), "username": "parti", "discriminator": "0", "avatar": None, "global_name": None}}
            resolus = {"users": {str(cible): membre["user"]}}
            if cible in self.membres:
                resolus["members"] = {str(cible): {**{k: v for k, v in membre.items() if k != "user"},
                                                   "permissions": str(self._droits(membre=cible))}}
        brutes += [{"name": n, "type": 3, "value": v} for n, v in options.items()]
        self.client._connection.parse_interaction_create({
            "id": str(ident), "application_id": str(BOT), "type": 2, "token": "jeton", "version": 1,
            "guild_id": str(serveur), "channel_id": "1", "locale": "fr", "entitlements": [],
            "authorizing_integration_owners": {}, "context": 0, "app_permissions": "0", "attachment_size_limit": 1,
            "member": {**self.membres[auteur], "permissions": str(self._droits(membre=auteur))},
            "data": {"id": "1", "name": nom, "type": 1, "guild_id": str(SERVEUR), "options": brutes,
                     "resolved": resolus}})
        await self.calme()
        return self.reponses

    async def calme(self):
        """Attend la fin des tâches lancées par le client."""
        autres = {asyncio.current_task(), *getattr(self, "taches_longues", ())}
        for _ in range(50):
            restantes = [t for t in asyncio.all_tasks() if t not in autres]
            if not restantes:
                return
            await asyncio.wait(restantes, timeout=1)

    async def requete_interaction(self, _adaptateur, route, session, *, payload=None, **__):
        await asyncio.sleep(0)
        assert route.method == "POST"
        donnees = payload.get("data", payload) if payload else {}
        if donnees and "content" in donnees:
            self.reponses.append(donnees["content"])
            if "callback" in route.url:
                assert donnees.get("flags") == 64, "une réponse du bot est visible du seul demandeur"
        elif payload:
            assert payload["type"] == 5 and donnees["flags"] == 64
        if "callback" in route.url:
            return {"interaction": {"id": "1", "type": 2}}
        return {**self.ajouter_message_prive(donnees.get("content", ""))}

    def ajouter_message_prive(self, contenu):
        return {"id": str(self.nouvel_id()), "channel_id": "1", "author": self.membres[BOT]["user"],
                "content": contenu, "timestamp": "2026-01-01T00:00:00+00:00", "edited_timestamp": None, "tts": False,
                "mention_everyone": False, "mentions": [], "mention_roles": [], "attachments": [], "embeds": [],
                "pinned": False, "type": 0}

    def brancher(self, monkeypatch):
        faux = self

        async def requete(adaptateur, route, session, **kw):
            return await faux.requete_interaction(adaptateur, route, session, **kw)
        monkeypatch.setattr(async_.AsyncWebhookAdapter, "request", requete)

    # --- lecture par les tests ---------------------------------------------

    def role(self, nom):
        trouves = [int(r["id"]) for r in self.roles.values() if r["name"] == nom]
        assert len(trouves) == 1, (nom, trouves)
        return trouves[0]

    def salon(self, nom):
        trouves = [int(s["id"]) for s in self.salons.values() if s["name"] == nom]
        assert len(trouves) == 1, (nom, trouves)
        return trouves[0]


_G, _S = r"/guilds/(\d+)", r"/channels/(\d+)"
_F = FauxDiscord
_ROUTES = [
    ("GET", f"{_G}/roles", _F.lire_roles),
    ("POST", f"{_G}/roles", _F.creer_role),
    ("PATCH", f"{_G}/roles", _F.deplacer_roles),
    ("PATCH", rf"{_G}/roles/(\d+)", _F.modifier_role),
    ("PATCH", _G, _F.modifier_serveur),
    ("GET", f"{_G}/channels", _F.lire_salons),
    ("POST", f"{_G}/channels", _F.creer_salon),
    ("PATCH", _S, _F.modifier_salon),
    ("GET", f"{_S}/messages", _F.lire_messages),
    ("POST", f"{_S}/messages", _F.envoyer),
    ("PATCH", rf"{_S}/messages/(\d+)", _F.modifier_message),
    ("GET", f"{_S}/messages/pins", _F.lire_epingles),
    ("PUT", rf"{_S}/messages/pins/(\d+)", _F.epingler),
    ("GET", f"{_G}/invites", _F.lire_invitations),
    ("POST", f"{_S}/invites", _F.creer_invitation),
    ("GET", f"{_S}/webhooks", _F.lire_webhooks),
    ("POST", f"{_S}/webhooks", _F.creer_webhook),
    ("GET", f"{_G}/members", _F.lire_membres),
    ("GET", rf"{_G}/members/(\d+)", _F.lire_membre),
    ("DELETE", rf"{_G}/members/(\d+)/roles/(\d+)", _F.retirer_role),
    ("PATCH", rf"{_G}/members/(\d+)", _F.modifier_membre),
    ("PUT", rf"{_G}/members/(\d+)/roles/(\d+)", _F.donner_role),
    ("PUT", rf"/applications/(\d+)/guilds/(\d+)/commands", _F.enregistrer_commandes),
]
