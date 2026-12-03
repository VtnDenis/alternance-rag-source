"""Extraction du texte d'un CV PDF, réutilisable par l'interface."""

import re
from pathlib import Path

from pypdf import PdfReader


def nettoyer_texte(texte: str) -> str:
    """Normalise les fins de ligne et supprime les espaces et lignes vides en trop."""
    texte = texte.replace("\r\n", "\n").replace("\r", "\n")
    lignes = [ligne.rstrip(" \t") for ligne in texte.split("\n")]
    texte = "\n".join(lignes)
    texte = re.sub(r"\n{3,}", "\n\n", texte)
    return texte.strip()


def extraire_texte_cv(chemin: str | Path) -> str:
    """Retourne le texte nettoyé d'un CV PDF, avec des erreurs explicites."""
    chemin = Path(chemin)
    if not chemin.is_file():
        raise FileNotFoundError(f"CV introuvable : {chemin}")
    if chemin.suffix.lower() != ".pdf":
        raise ValueError(
            f"Format non pris en charge ({chemin.suffix or 'sans extension'}) : "
            "un PDF est attendu."
        )

    try:
        lecteur = PdfReader(str(chemin))
        texte = "\n".join((page.extract_text() or "") for page in lecteur.pages)
    except Exception as exc:
        raise ValueError(f"PDF illisible ou protégé : {chemin}") from exc

    texte = nettoyer_texte(texte)
    if not texte:
        raise ValueError(
            f"Aucun texte extractible dans {chemin} : "
            "le PDF est probablement scanné ou vide."
        )
    return texte
