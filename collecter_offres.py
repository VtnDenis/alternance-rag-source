"""Télécharge ou réutilise des offres d'alternance au format JSONL."""

import argparse
import sys
from pathlib import Path

from alternance_rag.client_lba import ErreurLBA, rechercher_offres
from alternance_rag.configuration import Configuration
from alternance_rag.offres import (
    dedupliquer_offres,
    ecrire_jsonl,
    lire_jsonl,
    normaliser_offre,
    valider_offre,
)


def construire_parseur() -> argparse.ArgumentParser:
    parseur = argparse.ArgumentParser(
        description="Télécharge des offres d'alternance via La bonne alternance, "
        "ou réutilise un snapshot JSONL normalisé."
    )
    parseur.add_argument(
        "--sortie",
        default="donnees/offres.jsonl",
        help="Fichier JSONL de sortie (défaut : donnees/offres.jsonl).",
    )
    parseur.add_argument(
        "--snapshot",
        help="Snapshot JSONL normalisé à réutiliser au lieu d'appeler l'API.",
    )
    parseur.add_argument("--longitude", type=float, help="Longitude du centre de recherche.")
    parseur.add_argument("--latitude", type=float, help="Latitude du centre de recherche.")
    parseur.add_argument("--radius", type=float, help="Rayon de recherche en km (0 à 200).")
    parseur.add_argument("--romes", help="Codes ROME séparés par des virgules.")
    parseur.add_argument(
        "--departements", help="Départements séparés par des virgules (ex. 75,92,06)."
    )
    parseur.add_argument(
        "--niveau-diplome",
        choices=["3", "4", "5", "6", "7"],
        help="Niveau de diplôme visé à la fin des études.",
    )
    return parseur


def _liste(valeur: str | None) -> list[str] | None:
    if not valeur:
        return None
    elements = [element.strip() for element in valeur.split(",") if element.strip()]
    return elements or None


def _collecter_live(configuration: Configuration, arguments) -> tuple[list[dict], int]:
    brutes = rechercher_offres(
        configuration,
        longitude=arguments.longitude,
        latitude=arguments.latitude,
        radius=arguments.radius,
        romes=_liste(arguments.romes),
        departements=_liste(arguments.departements),
        target_diploma_level=arguments.niveau_diplome,
    )
    offres = []
    rejets = 0
    for brute in brutes:
        try:
            offre = normaliser_offre(brute)
        except ValueError as exc:
            rejets += 1
            print(f"Offre ignorée : {exc}", file=sys.stderr)
            continue
        erreurs = valider_offre(offre)
        if erreurs:
            rejets += 1
            print(f"Offre ignorée : {', '.join(erreurs)}", file=sys.stderr)
            continue
        offres.append(offre)
    return offres, rejets


def _charger_snapshot(chemin: str) -> tuple[list[dict], int]:
    offres = []
    rejets = 0
    for offre in lire_jsonl(chemin):
        erreurs = valider_offre(offre)
        if erreurs:
            rejets += 1
            print(f"Offre ignorée : {', '.join(erreurs)}", file=sys.stderr)
            continue
        offres.append(offre)
    return offres, rejets


def main(argv: list[str] | None = None) -> int:
    arguments = construire_parseur().parse_args(argv)
    if arguments.snapshot and any(
        valeur is not None
        for valeur in (
            arguments.longitude,
            arguments.latitude,
            arguments.radius,
            arguments.romes,
            arguments.departements,
            arguments.niveau_diplome,
        )
    ):
        print(
            "Avertissement : les filtres d'API sont ignorés en mode snapshot.",
            file=sys.stderr,
        )

    try:
        if arguments.snapshot:
            offres, rejets = _charger_snapshot(arguments.snapshot)
        else:
            configuration = Configuration.depuis_environnement()
            offres, rejets = _collecter_live(configuration, arguments)
        avant = len(offres)
        offres = dedupliquer_offres(offres)
        ecrire_jsonl(offres, arguments.sortie)
    except (ErreurLBA, OSError, ValueError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1

    print(
        f"{len(offres)} offre(s) écrite(s) dans {arguments.sortie} "
        f"({rejets} ignorée(s), {avant - len(offres)} doublon(s))."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
