"""Bot permanent : accréditations, arrivées, départs et alertes.

Il ne conserve rien entre deux démarrages : tout est relu sur Discord.
"""

import asyncio
import logging

import discord
from discord import app_commands

from .configuration import Configuration
from .installation import Structure, creer_invitation
from .permissions import NOMS_DISCORD, acces_bot_salon, droits_bot

LONGUEUR_ALERTE = 1500
DELAI_ALERTE = 60.0  # secondes, par membre
_AUCUNE, _TOUTES = "*aucune", "*toutes"  # une clé de rôle ne commence jamais par « * »
_PROTEGE = "Ce compte est protégé par la hiérarchie des rôles."
_journal = logging.getLogger(__name__)
_nom = discord.utils.escape_markdown


def controler_droits(structure: Structure, config: Configuration) -> list[str]:
    """Ce qui empêchera une fonction du bot de marcher, sans l'empêcher de démarrer."""
    moi = structure.role_bot.guild.me
    avertissements = []
    if not moi.guild_permissions.manage_roles:
        avertissements.append(f"Il manque au bot la permission « {NOMS_DISCORD['manage_roles']} » : "
                              "il ne pourra pas changer les accréditations.")
    salons = {s.nom: s for c in config.categories for s in c.salons}
    for nom in dict.fromkeys((config.bot.salon_journal, config.bot.salon_alerte, config.bot.salon_invitation)):
        droits = structure.salons[nom].permissions_for(moi)
        voulus = set(acces_bot_salon(config, salons[nom])) & (
            droits_bot(config).permanent | {"mention_everyone"})
        manquants = [NOMS_DISCORD[d] for d in sorted(voulus) if not getattr(droits, d)]
        if manquants:
            avertissements.append(f"Dans le salon « {nom} », il manque au bot : {', '.join(manquants)}. "
                                  "Relancez --installer.")
    for cle in (config.fonctions.candidat, config.fonctions.invite, config.fonctions.membre,
                *config.fonctions.specialites):
        if structure.roles[cle] >= moi.top_role:
            avertissements.append(f"Le rôle « {structure.roles[cle].name} » est au-dessus de celui du bot, "
                                  "qui ne pourra pas l'attribuer.")
    return avertissements


class Relais(discord.Client):
    def __init__(self, config: Configuration, serveur_id: int, permanent: bool = True):
        # « Server Members » est une intention réservée : l'installation seule s'en passe.
        super().__init__(intents=discord.Intents(guilds=True, members=permanent),
                         allowed_mentions=discord.AllowedMentions.none(), chunk_guilds_at_startup=False)
        self.config = config
        self.serveur_id = serveur_id
        self.pret = asyncio.Event()
        self.en_service = False
        self.structure: Structure | None = None
        self._rattrapage = asyncio.Lock()
        self.tree = app_commands.CommandTree(self)
        self.tree.error(self._erreur_de_commande)
        if permanent:
            self._declarer_commandes()

    # --- démarrage ---------------------------------------------------------------

    async def mettre_en_service(self, structure: Structure) -> None:
        self.structure = structure
        await self.tree.sync(guild=discord.Object(self.serveur_id))
        self.en_service = True
        await self._rattraper()
        await self._noter(self.config.textes["bot_en_ligne"])

    async def on_ready(self):
        self.pret.set()
        if self.en_service:  # nouvelle session : des arrivées ont pu être manquées
            await self._rattraper()

    async def _rattraper(self):
        async with self._rattrapage:
            recus = refuses = 0
            serveur = self.get_guild(self.serveur_id)
            async for membre in serveur.fetch_members(limit=None):
                if (not membre.bot and membre.id != serveur.owner_id
                        and not membre.guild_permissions.administrator and not self._accredite(membre)):
                    if await self._donner_role_candidat(membre) is None:
                        recus += 1
                    else:
                        refuses += 1
            if recus or refuses:
                await self._noter(f"Arrivées pendant l'arrêt du bot : {recus} rôle(s) donné(s), {refuses} échec(s).")

    # --- outils --------------------------------------------------------------------

    def _a_un_role(self, membre, cles):
        return bool({r.id for r in membre.roles} & {self.structure.roles[c].id for c in cles})

    def _accredite(self, membre):
        f = self.config.fonctions
        return self._a_un_role(membre, (f.candidat, f.invite, *f.interne))

    async def _noter(self, texte):
        try:
            await self.structure.salons[self.config.bot.salon_journal].send(texte[:2000])
        except discord.HTTPException as exc:
            _journal.warning("Journal non écrit (HTTP %s).", exc.status)

    async def _autorise(self, interaction, cles):
        if (not self.en_service or interaction.guild_id != self.serveur_id
                or not isinstance(interaction.user, discord.Member)):
            await self._repondre(interaction, self.config.textes["hors_service"])
            return False
        if interaction.user.id != interaction.guild.owner_id and not self._a_un_role(interaction.user, cles):
            await self._repondre(interaction, self.config.textes["refus_acces"])
            return False
        return True

    @staticmethod
    async def _repondre(interaction, texte):
        """Toute réponse n'est visible que du demandeur."""
        envoyer = (interaction.followup.send if interaction.response.is_done()
                   else interaction.response.send_message)
        await envoyer(texte, ephemeral=True)

    # --- arrivées et départs ---------------------------------------------------------

    async def _donner_role_candidat(self, membre):
        """Rend le code HTTP du refus, ou None."""
        try:
            await membre.add_roles(self.structure.roles[self.config.fonctions.candidat],
                                   reason="Arrivée sur le serveur")
        except discord.HTTPException as exc:
            return exc.status
        return None

    async def on_member_join(self, membre):
        if self.en_service and membre.guild.id == self.serveur_id and not membre.bot:
            refus = await self._donner_role_candidat(membre)
            suite = f" n'a pas reçu le rôle de candidat (HTTP {refus})" if refus else ""
            await self._noter(f"Arrivée : {_nom(str(membre))} ({membre.id}){suite}.")

    async def on_raw_member_remove(self, depart):
        # Forme « raw » : le membre n'est pas forcément en mémoire.
        if self.en_service and depart.guild_id == self.serveur_id:
            await self._noter(f"Départ : {_nom(str(depart.user))} ({depart.user.id}).")

    # --- commandes ---------------------------------------------------------------------

    def _declarer_commandes(self):
        f, noms = self.config.fonctions, self.config.commandes

        async def membre(interaction: discord.Interaction, joueur: discord.Member):
            await self._accrediter(interaction, joueur, f.membre)

        async def invite(interaction: discord.Interaction, joueur: discord.Member):
            await self._accrediter(interaction, joueur, f.invite)

        async def candidat(interaction: discord.Interaction, joueur: discord.Member):
            await self._accrediter(interaction, joueur, f.candidat)

        async def invitation(interaction: discord.Interaction):
            await self._inviter(interaction)

        async def specialite(interaction: discord.Interaction, profil: str):
            await self._specialiser(interaction, profil)

        async def alerte(interaction: discord.Interaction,
                         situation: app_commands.Range[str, 1, LONGUEUR_ALERTE]):
            await self._alerter(interaction, situation)

        joueur = app_commands.describe(joueur="Joueur présent sur le serveur")
        commandes = [
            ("membre", joueur(membre), "Accepter un joueur dans l'alliance"),
            ("invite", joueur(invite), "Accueillir un invité d'une autre alliance"),
            ("candidat", joueur(candidat), "Placer ou replacer un joueur parmi les candidats"),
            ("invitation", invitation, "Créer une invitation pour une personne, valable 24 heures"),
        ]
        if f.specialites:
            roles = {r.cle: r.nom for r in self.config.roles}
            choix = [(roles[cle], cle) for cle in f.specialites]
            if len(choix) > 1:
                choix.append((self.config.textes["specialite_toutes"], _TOUTES))
            choix.append((self.config.textes["specialite_aucune"], _AUCUNE))
            app_commands.choices(profil=[app_commands.Choice(name=n, value=v) for n, v in choix])(specialite)
            app_commands.describe(profil="Votre style de jeu")(specialite)
            commandes.append(("specialite", specialite, "Choisir sa spécialité"))
        app_commands.describe(situation="Coordonnées, heure d'arrivée, attaquant")(alerte)
        app_commands.checks.cooldown(1, DELAI_ALERTE, key=lambda i: i.user.id)(alerte)
        commandes.append(("alerte", alerte, "Demander une défense groupée"))
        for fonction, rappel, description in commandes:
            self.tree.add_command(
                app_commands.Command(name=noms[fonction], description=description, callback=rappel),
                guild=discord.Object(self.serveur_id))

    async def _accrediter(self, interaction, joueur, cle):
        f, roles = self.config.fonctions, self.structure and self.structure.roles
        if not await self._autorise(interaction, f.staff):
            return
        serveur, auteur = interaction.guild, interaction.user
        if (joueur.bot or joueur.id == serveur.owner_id or joueur.guild_permissions.administrator
                or self._a_un_role(joueur, f.staff) or joueur.top_role >= serveur.me.top_role
                or (auteur.id != serveur.owner_id and joueur.top_role >= auteur.top_role)):
            await self._repondre(interaction, _PROTEGE)
            return
        await interaction.response.defer(ephemeral=True)
        geres = {roles[c].id for c in (f.candidat, f.invite, f.membre, *f.specialites)}
        gardes = [r for r in joueur.roles if not r.is_default() and r.id not in geres]
        # Une seule requête : jamais d'instant sans accréditation ni avec deux.
        await joueur.edit(roles=[*gardes, roles[cle]], reason=f"Accréditation par {auteur.id}")
        await self._noter(f"Accréditation : {_nom(str(joueur))} ({joueur.id}) → {_nom(roles[cle].name)}, "
                          f"par {_nom(str(auteur))} ({auteur.id}).")
        await self._repondre(interaction, f"{_nom(joueur.display_name)} : {_nom(roles[cle].name)}")

    async def _inviter(self, interaction):
        if not await self._autorise(interaction, self.config.fonctions.staff):
            return
        await interaction.response.defer(ephemeral=True)
        auteur = interaction.user
        invitation = await creer_invitation(self.structure.salons[self.config.bot.salon_invitation],
                                            f"Demandée par {auteur.id}")
        await self._noter(f"Invitation créée par {_nom(str(auteur))} ({auteur.id}).")
        await self._repondre(interaction, f"Invitation pour une seule personne, valable 24 heures : {invitation.url}")

    async def _specialiser(self, interaction, profil):
        f = self.config.fonctions
        if not await self._autorise(interaction, f.interne):
            return
        membre, serveur = interaction.user, interaction.guild
        if membre.id == serveur.owner_id or membre.top_role >= serveur.me.top_role:
            await self._repondre(interaction, "Votre rôle est au-dessus de celui du bot : "
                                              "choisissez vos spécialités vous-même, dans les réglages du serveur.")
            return
        await interaction.response.defer(ephemeral=True)
        roles = self.structure.roles
        geres = {roles[c].id for c in f.specialites}
        gardes = [r for r in membre.roles if not r.is_default() and r.id not in geres]
        voulus = [roles[c] for c in f.specialites if profil in (c, _TOUTES)]
        await membre.edit(roles=[*gardes, *voulus], reason="Spécialité choisie par le membre")
        await self._repondre(interaction, "Spécialité enregistrée.")

    async def _alerter(self, interaction, situation):
        if not await self._autorise(interaction, self.config.fonctions.interne):
            return
        await interaction.response.defer(ephemeral=True)
        role, textes = self.structure.roles[self.config.fonctions.alerte], self.config.textes
        await self.structure.salons[self.config.bot.salon_alerte].send(
            f"🚨 **{textes['alerte_titre']}** {role.mention}\n"
            f"Demandée par {_nom(interaction.user.display_name)}\n{situation}",
            allowed_mentions=discord.AllowedMentions(everyone=False, users=False, roles=[role]))
        await self._repondre(interaction, textes["alerte_envoyee"])

    async def _erreur_de_commande(self, interaction, erreur):
        origine = getattr(erreur, "original", erreur)
        if isinstance(erreur, app_commands.CommandOnCooldown):
            texte = f"Attendez encore {int(erreur.retry_after) + 1} seconde(s) avant de relancer cette commande."
        elif isinstance(erreur, app_commands.TransformerError):
            texte = "Cette personne n'est plus sur le serveur."
        elif isinstance(origine, discord.Forbidden):
            texte = "Discord refuse : le bot n'a pas la permission nécessaire, ou son rôle est trop bas."
        elif isinstance(origine, discord.NotFound):
            texte = "Un salon, un rôle ou un membre a disparu. Le staff peut relancer --installer."
        else:
            texte = "Commande non exécutée. Consultez les messages du bot."
            _journal.error("Commande en erreur : %s", type(origine).__name__)
        try:
            await self._repondre(interaction, texte)
        except discord.HTTPException as exc:
            _journal.warning("Réponse non envoyée (HTTP %s).", exc.status)
