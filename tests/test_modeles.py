from types import SimpleNamespace

import httpx
import openai
import pytest

from alternance_rag import modeles
from alternance_rag.configuration import Configuration


def _configuration(**remplacements):
    valeurs = {
        "lba_api_key": None,
        "openai_api_key": "cle-test-secrete",
        "openai_base_url": "https://chat.exemple/v1",
        "openai_embedding_base_url": "https://emb.exemple/v1",
        "openai_chat_model": "modele-chat",
        "openai_embedding_model": "modele-embedding",
    }
    valeurs.update(remplacements)
    return Configuration(**valeurs)


class FauxCompletions:
    def __init__(self, resultat=None, erreur=None):
        self.parametres = None
        self.resultat = resultat
        self.erreur = erreur

    def create(self, **parametres):
        self.parametres = parametres
        if self.erreur is not None:
            raise self.erreur
        return self.resultat


def _client_chat(resultat=None, erreur=None):
    completions = FauxCompletions(resultat=resultat, erreur=erreur)
    return SimpleNamespace(chat=SimpleNamespace(completions=completions)), completions


def _client_vide():
    return SimpleNamespace()


class FauxEmbeddingsAPI:
    def __init__(self, donnees):
        self.donnees = donnees
        self.parametres = None

    def create(self, **parametres):
        self.parametres = parametres
        return SimpleNamespace(data=self.donnees)


def test_construction_des_deux_clients_et_en_tetes(monkeypatch):
    captures = []

    class FauxOpenAI:
        def __init__(self, **parametres):
            captures.append(parametres)

    monkeypatch.setattr(modeles, "OpenAI", FauxOpenAI)

    modeles.ClientModeles(_configuration(), session="session-test")

    assert len(captures) == 2
    chat, embeddings = captures
    assert chat["base_url"] == "https://chat.exemple/v1"
    assert embeddings["base_url"] == "https://emb.exemple/v1"
    assert chat["api_key"] == "cle-test-secrete"
    assert chat["default_headers"]["User-Agent"] == modeles.USER_AGENT
    assert "x-opencode-session" not in embeddings["default_headers"]
    assert "x-opencode-session" not in chat["default_headers"]
    assert chat["timeout"] == modeles.DELAI_REQUETE == 60.0
    assert embeddings["timeout"] == modeles.DELAI_REQUETE


def test_cle_absente_signalee_sans_fuite():
    with pytest.raises(modeles.ErreurModele) as info:
        modeles.ClientModeles(_configuration(openai_api_key=None))

    assert "OPENAI_API_KEY" in str(info.value)


def test_embeddings_modele_et_ordre_des_vecteurs():
    api = FauxEmbeddingsAPI(
        [
            SimpleNamespace(index=1, embedding=[0.2, 0.3]),
            SimpleNamespace(index=0, embedding=[0.1, 0.2]),
        ]
    )
    client = modeles.ClientModeles(
        _configuration(),
        client_chat=_client_vide(),
        client_embeddings=SimpleNamespace(embeddings=api),
    )

    vecteurs = client.embeddings(["premier", "second"])

    assert vecteurs == [[0.1, 0.2], [0.2, 0.3]]
    assert api.parametres["model"] == "modele-embedding"
    assert api.parametres["input"] == ["premier", "second"]
    assert "extra_headers" not in api.parametres


def test_chat_texte_usage_et_en_tete_de_session():
    reponse = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="Bonjour", tool_calls=None)
            )
        ],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )
    faux, completions = _client_chat(resultat=reponse)
    client = modeles.ClientModeles(
        _configuration(),
        client_chat=faux,
        client_embeddings=_client_vide(),
        session="ma-session",
    )

    resultat = client.chat([{"role": "user", "content": "Bonjour"}])

    assert resultat.texte == "Bonjour"
    assert resultat.appels_outils == []
    assert resultat.usage == {
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "total_tokens": 15,
    }
    assert completions.parametres["model"] == "modele-chat"
    assert completions.parametres["reasoning_effort"] == "low"
    assert completions.parametres["extra_headers"] == {
        "x-opencode-session": "ma-session"
    }
    assert "tools" not in completions.parametres


def test_chat_retourne_les_appels_d_outils():
    reponse = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="appel-1",
                            function=SimpleNamespace(
                                name="chercher_offres",
                                arguments='{"rome": "M1805"}',
                            ),
                        )
                    ],
                )
            )
        ],
        usage=None,
    )
    faux, completions = _client_chat(resultat=reponse)
    client = modeles.ClientModeles(
        _configuration(),
        client_chat=faux,
        client_embeddings=_client_vide(),
    )
    outils = [{"type": "function", "function": {"name": "chercher_offres"}}]

    resultat = client.chat([{"role": "user", "content": "Cherche"}], outils=outils)

    assert resultat.texte == ""
    assert resultat.appels_outils == [
        {"id": "appel-1", "nom": "chercher_offres", "arguments": {"rome": "M1805"}}
    ]
    assert resultat.usage == {}
    assert completions.parametres["tools"] == outils


def test_erreur_de_connexion_traduite():
    erreur = openai.APIConnectionError(
        message="panne", request=httpx.Request("POST", "https://exemple.invalid")
    )
    faux, _ = _client_chat(erreur=erreur)
    client = modeles.ClientModeles(
        _configuration(openai_api_key="cle-secrete-a-ne-pas-afficher"),
        client_chat=faux,
        client_embeddings=_client_vide(),
    )

    with pytest.raises(modeles.ErreurModele) as info:
        client.chat([{"role": "user", "content": "Bonjour"}])

    assert "Impossible de joindre" in str(info.value)
    assert "cle-secrete-a-ne-pas-afficher" not in str(info.value)


def test_erreur_http_traduite():
    requete = httpx.Request("POST", "https://exemple.invalid")
    erreur = openai.APIStatusError(
        "refus", response=httpx.Response(401, request=requete), body=None
    )
    faux, _ = _client_chat(erreur=erreur)
    client = modeles.ClientModeles(
        _configuration(),
        client_chat=faux,
        client_embeddings=_client_vide(),
    )

    with pytest.raises(modeles.ErreurModele) as info:
        client.chat([{"role": "user", "content": "Bonjour"}])

    assert "401" in str(info.value)
    assert "refusée" in str(info.value)


def test_delai_depasse_traduit():
    erreur = openai.APITimeoutError(
        request=httpx.Request("POST", "https://exemple.invalid")
    )
    faux, _ = _client_chat(erreur=erreur)
    client = modeles.ClientModeles(
        _configuration(),
        client_chat=faux,
        client_embeddings=_client_vide(),
    )

    with pytest.raises(modeles.ErreurModele) as info:
        client.chat([{"role": "user", "content": "Bonjour"}])

    assert "Délai dépassé" in str(info.value)
