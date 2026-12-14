"""Ligne de commande."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .configuration import ErreurConfiguration, charger
from .plan import rendre_plan


def main(argv: list[str] | None = None) -> int:
    for flux in (sys.stdout, sys.stderr):
        # Une console Windows ancienne ne sait pas afficher tous les caractères.
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(errors="replace")
    analyseur = argparse.ArgumentParser(
        prog="discord-alliance-kit",
        description="Installe et anime le serveur Discord d'une alliance OGame.")
    analyseur.add_argument("--version", action="version", version=__version__)
    analyseur.add_argument("--config", type=Path, required=True, metavar="FICHIER",
                           help="configuration YAML de l'alliance")
    analyseur.add_argument("--plan", action="store_true", required=True,
                           help="afficher hors ligne ce qui sera créé")
    args = analyseur.parse_args(argv)
    try:
        config = charger(args.config)
    except ErreurConfiguration as exc:
        print("Configuration refusée :", *(f"  - {e}" for e in exc.erreurs), sep="\n", file=sys.stderr)
        return 2
    print(rendre_plan(config), end="")
    actifs = [nom for nom, module in config.modules.items() if module["actif"]]
    if actifs:
        print(f"Modules pas encore disponibles : {', '.join(actifs)}.", file=sys.stderr)
    return 0
