import copy
import json

import pytest

from alternance_rag.agent import (
    MAX_APPELS,
    MAX_FILTRES,
    OUTILS,
    AgentOffres,
    ExecuteurOutils,
)
from alternance_rag.modeles import ReponseChat


def _offre(numero, **remplacements):
    offre = {
        "id_offre": f"corpus:{numero:03d}",
        "titre": f"Titre {numero}",
        "entreprise": f"Entreprise {numero}",
        "lieu": "Nanterre",
        "departement": "92",
        "url": f"https://exemple.test/{numero}",
        "source": "test",
        "type_contrat": ["Apprentissage"],
        "diplome_requis": "Master",
        "niveau_diplome_europeen": "7",
        "mode_travail": "présentiel",
        "duree_mois": 12,
        "description": "Analyse de données.",
        "romes": ["M1403"],
    }
    offre.update(remplacements)
    return offre


OFFRES = [
    _offre(1),
    _offre(
        2,
        lieu="Paris",
        departement="75",
        type_contrat="Professionnalisation",
        diplome_requis=None,
        niveau_diplome="Licence",
        niveau_diplome_europeen="6",
        mode_travail="télétravail",
        duree_mois=24,
    ),
]


def _passage(offre):
    return {
        "id_offre": offre["id_offre"],
        "texte": f"Passage de {offre['id_offre']}",
        "titre": offre["titre"],
        "entreprise": offre["entreprise"],
        "lieu": offre["lieu"],
        "url": offre["url"],
        "source": "test",
    }


class FauxIndex:
    def __init__(self, passages):
        self.passages = list(passages)
        self.requetes = []

    def rechercher(self, question, k=20, top=5):
        self.requetes.append({"question": question, "k": k, "top": top})
        return self.passages[:top]


class FauxClient:
    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.appels = []

    def chat(self, messages, outils=None):
        self.appels.append(
            {"messages": copy.deepcopy(messages), "outils": copy.deepcopy(outils)}
        )
        if not self.reponses:
            raise AssertionError("Le faux client n'a plus de réponse.")
        return self.reponses.pop(0)


def _appel(identifiant, nom, arguments):
    return {"id": identifiant, "nom": nom, "arguments": arguments}


def test_schemas_des_trois_outils():
    noms = [outil["function"]["name"] for outil in OUTILS]
    assert noms == ["rechercher_offres", "filtrer_offres", "comparer_offres"]
    assert OUTILS[0]["function"]["parameters"]["required"] == ["requete"]
    assert "ids_offres" in OUTILS[2]["function"]["parameters"]["properties"]


def test_executeur_recherche_plafonne_a_cinq():
    offres = [_offre(numero) for numero in range(1, 8)]
    index = FauxIndex([_passage(offre) for offre in offres])
    executeur = ExecuteurOutils(offres, index)

    resultat = executeur.executer(
        "rechercher_offres", {"requete": "data", "top": 5}
    )

    assert len(resultat["offres"]) == 5
    assert index.requetes[0]["top"] == 20


def test_executeur_filtre_normalise_et_plafonne():
    offres = [_offre(numero) for numero in range(1, 61)]
    executeur = ExecuteurOutils(offres, FauxIndex([]))

    resultat = executeur.executer("filtrer_offres", {"departement": "92"})

    assert resultat["nombre"] == 60
    assert len(resultat["offres"]) == MAX_FILTRES


def test_executeur_filtre_contrat_liste_et_diplome_absent():
    executeur = ExecuteurOutils(OFFRES, FauxIndex([]))

    resultat = executeur.executer(
        "filtrer_offres",
        {
            "departement": "92",
            "mode_travail": "PRESENTIEL",
            "diplome_requis": "master",
            "type_contrat": "apprentissage",
            "duree_max_mois": 12,
        },
    )
    assert [offre["id_offre"] for offre in resultat["offres"]] == ["corpus:001"]
    assert resultat["offres"][0]["type_contrat"] == "Apprentissage"

    resultat = executeur.executer(
        "filtrer_offres", {"diplome_requis": "licence", "mode_travail": "teletravail"}
    )
    assert [offre["id_offre"] for offre in resultat["offres"]] == ["corpus:002"]


def test_executeur_comparer_refuse_les_inconnus():
    executeur = ExecuteurOutils(OFFRES, FauxIndex([]))

    resultat = executeur.executer(
        "comparer_offres", {"ids_offres": ["corpus:001", "corpus:999"]}
    )
    assert "ids_inconnus" in resultat
    assert resultat["ids_inconnus"] == ["corpus:999"]

    resultat = executeur.executer("comparer_offres", {"ids_offres": ["corpus:001"]})
    assert resultat["offres"][0]["url"] == "https://exemple.test/1"
    assert resultat["offres"][0]["description"] == "Analyse de données."


def test_executeur_erreurs_json_pour_outil_et_arguments():
    executeur = ExecuteurOutils(OFFRES, FauxIndex([]))

    assert "Outil inconnu" in executeur.executer("inconnu", {})["erreur"]
    assert "objet JSON" in executeur.executer("filtrer_offres", [])["erreur"]
    assert "duree_max_mois" in executeur.executer(
        "filtrer_offres", {"duree_max_mois": "beaucoup"}
    )["erreur"]


def test_agent_appelle_les_trois_outils_et_reconstitue_les_messages():
    client = FauxClient(
        [
            ReponseChat(
                texte="",
                appels_outils=[
                    _appel("call-1", "rechercher_offres", {"requete": "data", "top": 5}),
                    _appel(
                        "call-2",
                        "filtrer_offres",
                        {
                            "departement": "92",
                            "diplome_requis": "master",
                            "type_contrat": "apprentissage",
                        },
                    ),
                    _appel(
                        "call-3",
                        "comparer_offres",
                        {"ids_offres": ["corpus:001", "corpus:002"]},
                    ),
                ],
                usage={"prompt_tokens": 7, "completion_tokens": 3},
            ),
            ReponseChat(
                texte="Je recommande [corpus:001].",
                usage={"prompt_tokens": 5, "completion_tokens": 2},
            ),
        ]
    )
    agent = AgentOffres(OFFRES, client, FauxIndex([_passage(offre) for offre in OFFRES]))

    reponse = agent.repondre("Quelle offre pour moi ?")

    assert len(client.appels) == 2
    messages = client.appels[1]["messages"]
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    assert messages[2]["role"] == "assistant"
    assert [appel["function"]["name"] for appel in messages[2]["tool_calls"]] == [
        "rechercher_offres",
        "filtrer_offres",
        "comparer_offres",
    ]
    outils = [message for message in messages if message["role"] == "tool"]
    assert [message["tool_call_id"] for message in outils] == [
        "call-1",
        "call-2",
        "call-3",
    ]
    assert "offres" in json.loads(outils[0]["content"])
    assert "offres" in json.loads(outils[1]["content"])
    assert "offres" in json.loads(outils[2]["content"])

    assert reponse.texte == "Je recommande [corpus:001]."
    assert reponse.outils_utilises == [
        "rechercher_offres",
        "filtrer_offres",
        "comparer_offres",
    ]
    assert reponse.ids_retrouves == ["corpus:001", "corpus:002"]
    assert reponse.usage == {"prompt_tokens": 12, "completion_tokens": 5}
    assert reponse.citations == ["corpus:001"]


def test_agent_transmet_les_erreurs_au_modele_sans_boucler():
    client = FauxClient(
        [
            ReponseChat(
                texte="",
                appels_outils=[
                    _appel("call-1", "outil_inconnu", {}),
                    _appel("call-2", "filtrer_offres", {"duree_max_mois": "abc"}),
                    _appel("call-3", "comparer_offres", {"ids_offres": ["corpus:999"]}),
                ],
            ),
            ReponseChat(texte="Je ne sais pas."),
        ]
    )
    agent = AgentOffres(OFFRES, client, FauxIndex([]))

    reponse = agent.repondre("Question")

    messages = client.appels[1]["messages"]
    outils = [message for message in messages if message["role"] == "tool"]
    assert "Outil inconnu" in json.loads(outils[0]["content"])["erreur"]
    assert "duree_max_mois" in json.loads(outils[1]["content"])["erreur"]
    assert json.loads(outils[2]["content"])["ids_inconnus"] == ["corpus:999"]
    assert reponse.outils_utilises == ["filtrer_offres", "comparer_offres"]
    assert reponse.offres == []


def test_agent_limite_a_six_appels():
    appel = ReponseChat(
        texte="",
        appels_outils=[
            _appel("call-1", "rechercher_offres", {"requete": "data", "top": 5})
        ],
    )
    client = FauxClient([appel for _ in range(MAX_APPELS)])
    agent = AgentOffres(OFFRES, client, FauxIndex([_passage(OFFRES[0])]))

    reponse = agent.repondre("Question")

    assert len(client.appels) == MAX_APPELS
    assert reponse.texte == "Je ne sais pas."
    assert reponse.avertissements[0]["etape"] == "agent"
    assert "Limite de 6 appels" in reponse.avertissements[0]["message"]
    assert len(reponse.offres) == 1
