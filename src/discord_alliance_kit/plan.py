"""Ce que le kit créera sur le serveur, en texte. Ni réseau, ni Discord."""

from .configuration import Configuration, Salon, texte_guide


def rendre_plan(config: Configuration) -> str:
    lignes = [config.nom_serveur, "", "Rôles (haut → bas) :"]
    lignes += [f"  {role.nom}" for role in reversed(config.roles)]
    for categorie in config.categories:
        lignes += ["", categorie.nom]
        for salon in categorie.salons:
            signe = "♫" if salon.vocal else "#"
            suffixe = " | lecture seule" if salon.lecture_seule else ""
            lignes.append(f"  {signe} {salon.nom} | {', '.join(salon.roles_acces)}{suffixe}")
    lignes += ["", "Aucun salon existant hors de cette structure ne sera supprimé."]
    return "\n".join(lignes) + "\n"


def rendre_guide(config: Configuration, salon: Salon) -> str | None:
    return texte_guide(config.tag, salon.nom, salon.guide) if salon.guide else None
