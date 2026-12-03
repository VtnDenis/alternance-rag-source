"""Client minimal de l'API La bonne alternance (endpoint de recherche)."""

import requests

from alternance_rag.configuration import Configuration

URL_RECHERCHE = "https://api.apprentissage.beta.gouv.fr/api/job/v1/search"
DELAI_DEFAUT = 20


class ErreurLBA(Exception):
    """Erreur explicite d'un appel à La bonne alternance."""


def _message_http(statut: int | None) -> str:
    if statut == 401:
        return "Clé LBA_API_KEY refusée (HTTP 401). Vérifiez la valeur dans .env."
    if statut == 403:
        return "Accès refusé par l'API La bonne alternance (HTTP 403)."
    if statut == 429:
        return "Quota de l'API La bonne alternance dépassé (HTTP 429). Réessayez plus tard."
    if statut:
        return f"Erreur HTTP {statut} de l'API La bonne alternance."
    return "Impossible de joindre l'API La bonne alternance."


def rechercher_offres(
    configuration: Configuration,
    *,
    longitude: float | None = None,
    latitude: float | None = None,
    radius: float | None = None,
    romes: list[str] | None = None,
    departements: list[str] | None = None,
    target_diploma_level: str | None = None,
    timeout: int = DELAI_DEFAUT,
    session: requests.Session | None = None,
) -> list[dict]:
    """Retourne les offres brutes ; l'API ne propose pas de pagination sur cette route."""
    if not configuration.lba_api_key:
        raise ErreurLBA(
            "Clé LBA_API_KEY absente : renseignez-la dans .env pour le mode live."
        )
    if (longitude is None) != (latitude is None):
        raise ValueError("longitude et latitude doivent être fournies ensemble.")

    parametres: dict[str, object] = {}
    if longitude is not None and latitude is not None:
        parametres["longitude"] = longitude
        parametres["latitude"] = latitude
    if radius is not None:
        parametres["radius"] = radius
    if romes:
        parametres["romes"] = ",".join(romes)
    if departements:
        parametres["departements"] = list(departements)
    if target_diploma_level:
        parametres["target_diploma_level"] = target_diploma_level

    client = session or requests
    try:
        reponse = client.get(
            URL_RECHERCHE,
            headers={"Authorization": f"Bearer {configuration.lba_api_key}"},
            params=parametres,
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise ErreurLBA(
            f"Délai dépassé ({timeout} s) lors de l'appel à La bonne alternance."
        ) from exc
    except requests.RequestException as exc:
        raise ErreurLBA(
            "Impossible de joindre l'API La bonne alternance."
        ) from exc

    try:
        reponse.raise_for_status()
    except requests.RequestException as exc:
        raise ErreurLBA(_message_http(getattr(reponse, "status_code", None))) from exc

    try:
        donnees = reponse.json()
    except ValueError as exc:
        raise ErreurLBA("Réponse JSON invalide de l'API La bonne alternance.") from exc
    offres = donnees.get("jobs") if isinstance(donnees, dict) else None
    if not isinstance(offres, list):
        raise ErreurLBA("Réponse inattendue de l'API : la liste « jobs » est absente.")
    return offres
