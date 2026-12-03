"""Normalisation des offres La bonne alternance et échanges de fichiers JSONL."""

import json
import re
from pathlib import Path
from typing import Any, Iterable

MODES_TRAVAIL = {
    "onsite": "présentiel",
    "remote": "télétravail",
    "hybrid": "hybride",
}
CHAMPS_OBLIGATOIRES = ("id_offre", "titre")


def _dictionnaire(valeur: Any) -> dict:
    return valeur if isinstance(valeur, dict) else {}


def _texte(valeur: Any) -> str:
    return valeur.strip() if isinstance(valeur, str) else ""


def _liste_textes(valeur: Any) -> list[str]:
    if not isinstance(valeur, list):
        return []
    return [
        element.strip()
        for element in valeur
        if isinstance(element, str) and element.strip()
    ]


def _est_nombre(valeur: Any) -> bool:
    return isinstance(valeur, (int, float)) and not isinstance(valeur, bool)


def extraire_departement(adresse: str | None) -> str | None:
    """Déduit le département du code postal présent dans l'adresse."""
    if not adresse:
        return None
    correspondance = re.search(r"\b(\d{5})\b", adresse)
    if correspondance is None:
        return None
    code_postal = correspondance.group(1)
    if code_postal.startswith("97"):
        return code_postal[:3]
    if code_postal.startswith("20"):
        return "2A" if int(code_postal[2:]) < 200 else "2B"
    return code_postal[:2]


def normaliser_offre(brut: dict) -> dict:
    """Convertit une offre brute de l'API en enregistrement stable et lisible."""
    if not isinstance(brut, dict):
        raise ValueError("Offre invalide : un objet JSON est attendu.")

    identifiant = _dictionnaire(brut.get("identifier"))
    partenaire = _texte(identifiant.get("partner_label")) or "inconnu"
    id_partenaire = _texte(identifiant.get("partner_job_id"))
    id_lba = _texte(identifiant.get("id"))
    if id_partenaire:
        id_offre = f"{partenaire}:{id_partenaire}"
    elif id_lba:
        id_offre = f"lba:{id_lba}"
    else:
        raise ValueError("Offre sans identifiant exploitable (partner_job_id ou id).")

    workplace = _dictionnaire(brut.get("workplace"))
    location = _dictionnaire(workplace.get("location"))
    geopoint = _dictionnaire(location.get("geopoint"))
    coordonnees = geopoint.get("coordinates")
    longitude = latitude = None
    if isinstance(coordonnees, list) and len(coordonnees) >= 2:
        longitude = coordonnees[0] if _est_nombre(coordonnees[0]) else None
        latitude = coordonnees[1] if _est_nombre(coordonnees[1]) else None

    offre = _dictionnaire(brut.get("offer"))
    contrat = _dictionnaire(brut.get("contract"))
    publication = _dictionnaire(offre.get("publication"))
    diplome = _dictionnaire(offre.get("target_diploma"))
    candidature = _dictionnaire(brut.get("apply"))
    adresse = _texte(location.get("address"))
    mode = _texte(contrat.get("remote"))
    duree = contrat.get("duration")

    return {
        "id_offre": id_offre,
        "titre": _texte(offre.get("title")),
        "entreprise": _texte(workplace.get("name"))
        or _texte(workplace.get("brand"))
        or _texte(workplace.get("legal_name")),
        "description": _texte(offre.get("description")),
        "description_entreprise": _texte(workplace.get("description")),
        "lieu": adresse,
        "departement": extraire_departement(adresse),
        "latitude": latitude,
        "longitude": longitude,
        "type_contrat": _liste_textes(contrat.get("type")),
        "mode_travail": MODES_TRAVAIL.get(mode, mode or None),
        "date_publication": _texte(publication.get("creation")) or None,
        "date_debut": _texte(contrat.get("start")) or None,
        "duree_mois": duree if isinstance(duree, int) and not isinstance(duree, bool) else None,
        "niveau_diplome": _texte(diplome.get("label")) or None,
        "niveau_diplome_europeen": _texte(diplome.get("european")) or None,
        "romes": _liste_textes(offre.get("rome_codes")),
        "url": _texte(candidature.get("url")) or None,
        "source": partenaire,
        "siret": _texte(workplace.get("siret")) or None,
    }


def valider_offre(offre: dict) -> list[str]:
    """Retourne la liste des problèmes d'un enregistrement normalisé."""
    erreurs = []
    for champ in CHAMPS_OBLIGATOIRES:
        if not _texte(offre.get(champ)):
            erreurs.append(f"Champ obligatoire manquant : {champ}")
    for champ in ("latitude", "longitude"):
        valeur = offre.get(champ)
        if valeur is not None and not _est_nombre(valeur):
            erreurs.append(f"Champ non numérique : {champ}")
    for champ in ("type_contrat", "romes"):
        if not isinstance(offre.get(champ), list):
            erreurs.append(f"Champ devant être une liste : {champ}")
    return erreurs


def dedupliquer_offres(offres: Iterable[dict]) -> list[dict]:
    """Supprime les doublons par identifiant en conservant le premier et l'ordre."""
    resultat = []
    vus = set()
    for offre in offres:
        identifiant = offre.get("id_offre")
        if identifiant:
            if identifiant in vus:
                continue
            vus.add(identifiant)
        resultat.append(offre)
    return resultat


def ecrire_jsonl(offres: Iterable[dict], chemin: str | Path) -> int:
    """Écrit une offre par ligne en UTF-8 et retourne le nombre écrit."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    nombre = 0
    with chemin.open("w", encoding="utf-8", newline="\n") as fichier:
        for offre in offres:
            fichier.write(json.dumps(offre, ensure_ascii=False) + "\n")
            nombre += 1
    return nombre


def lire_jsonl(chemin: str | Path) -> list[dict]:
    """Lit un snapshot JSONL et signale précisément la ligne invalide."""
    chemin = Path(chemin)
    if not chemin.is_file():
        raise FileNotFoundError(f"Snapshot introuvable : {chemin}")

    offres = []
    with chemin.open("r", encoding="utf-8") as fichier:
        for numero, ligne in enumerate(fichier, start=1):
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                offre = json.loads(ligne)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Ligne {numero} invalide dans {chemin} : {exc.msg}"
                ) from exc
            if not isinstance(offre, dict):
                raise ValueError(
                    f"Ligne {numero} invalide dans {chemin} : un objet JSON est attendu."
                )
            offres.append(offre)
    return offres
