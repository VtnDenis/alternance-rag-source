import requests
import pytest

from alternance_rag.client_lba import URL_RECHERCHE, ErreurLBA, rechercher_offres
from alternance_rag.configuration import Configuration


def _configuration(cle_lba="cle-test"):
    return Configuration(
        lba_api_key=cle_lba,
        openai_api_key=None,
        openai_base_url="https://opencode.ai/inference/go/v1",
        openai_embedding_base_url="https://opencode.ai/inference/go/openai/v1",
        openai_chat_model="deepseek-v4.1-flash",
        openai_embedding_model="text-embedding-3-small",
    )


class FausseReponse:
    def __init__(self, charge=None, statut=200, json_invalide=False):
        self.charge = charge
        self.status_code = statut
        self._json_invalide = json_invalide

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)

    def json(self):
        if self._json_invalide:
            raise ValueError("contenu non JSON")
        return self.charge


class FausseSession:
    def __init__(self, reponse=None, erreur=None):
        self.reponse = reponse
        self.erreur = erreur
        self.url = None
        self.kwargs = None

    def get(self, url, **kwargs):
        self.url = url
        self.kwargs = kwargs
        if self.erreur is not None:
            raise self.erreur
        return self.reponse


def test_refus_sans_cle_sans_appel_reseau():
    session = FausseSession(erreur=AssertionError("appel réseau inattendu"))

    with pytest.raises(ErreurLBA, match="LBA_API_KEY"):
        rechercher_offres(_configuration(cle_lba=None), session=session)


def test_parametres_et_entete_authorization():
    jobs = [{"identifier": {"partner_job_id": "1"}}]
    session = FausseSession(FausseReponse({"jobs": jobs}))

    resultat = rechercher_offres(
        _configuration(),
        longitude=2.35,
        latitude=48.85,
        radius=30,
        romes=["M1805", "M1802"],
        departements=["75", "92"],
        target_diploma_level="7",
        session=session,
    )

    assert resultat == jobs
    assert session.url == URL_RECHERCHE
    assert session.kwargs["headers"] == {"Authorization": "Bearer cle-test"}
    assert session.kwargs["params"] == {
        "longitude": 2.35,
        "latitude": 48.85,
        "radius": 30,
        "romes": "M1805,M1802",
        "departements": ["75", "92"],
        "target_diploma_level": "7",
    }
    assert session.kwargs["timeout"] == 20


def test_coordonnees_incompletes_refusees():
    with pytest.raises(ValueError, match="ensemble"):
        rechercher_offres(_configuration(), longitude=2.35, session=FausseSession())


@pytest.mark.parametrize("statut", [401, 403, 429, 500])
def test_erreur_http_explicite(statut):
    session = FausseSession(FausseReponse(statut=statut))

    with pytest.raises(ErreurLBA, match=str(statut)):
        rechercher_offres(_configuration(), session=session)


def test_erreur_http_401_mentionne_la_cle():
    session = FausseSession(FausseReponse(statut=401))

    with pytest.raises(ErreurLBA, match="LBA_API_KEY"):
        rechercher_offres(_configuration(), session=session)


def test_delai_depasse():
    session = FausseSession(erreur=requests.Timeout())

    with pytest.raises(ErreurLBA, match="Délai"):
        rechercher_offres(_configuration(), timeout=5, session=session)


def test_api_injoignable():
    session = FausseSession(erreur=requests.ConnectionError())

    with pytest.raises(ErreurLBA, match="joindre"):
        rechercher_offres(_configuration(), session=session)


def test_reponse_json_invalide():
    session = FausseSession(FausseReponse(json_invalide=True))

    with pytest.raises(ErreurLBA, match="JSON"):
        rechercher_offres(_configuration(), session=session)


def test_reponse_sans_liste_jobs():
    session = FausseSession(FausseReponse({"recruiters": []}))

    with pytest.raises(ErreurLBA, match="jobs"):
        rechercher_offres(_configuration(), session=session)
