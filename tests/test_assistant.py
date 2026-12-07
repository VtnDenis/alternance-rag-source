import copy

import pytest

from alternance_rag.assistant import (
    PROMPT_BASE,
    PROMPT_RERANK,
    AssistantAlternance,
    ReponseAssistant,
    extraire_citations,
)
from alternance_rag.modeles import ReponseChat


OFFRES = [
    {
        "id_offre": "corpus:A",
        "titre": "Data Analyst",
        "entreprise": "Alpha",
        "lieu": "Nanterre",
        "departement": "92",
        "url": "https://exemple.test/a",
        "source": "test",
        "type_contrat": ["Apprentissage"],
        "diplome_requis": "Master",
        "niveau_diplome_europeen": "7",
        "mode_travail": "présentiel",
        "duree_mois": 12,
        "date_publication": "2026-05-12T08:00:00.000Z",
        "date_debut": "2026-09-01T00:00:00.000Z",
        "romes": ["M1805", "M1802"],
        "description": "Analyse de données.",
    },
    {
        "id_offre": "corpus:B",
        "titre": "Data Engineer",
        "entreprise": "Bêta",
        "lieu": "Paris",
        "departement": "75",
        "url": "https://exemple.test/b",
        "source": "test",
        "type_contrat": "Professionnalisation",
        "niveau_diplome": "Licence",
        "niveau_diplome_europeen": "6",
        "mode_travail": "télétravail",
        "duree_mois": 24,
        "date_publication": "2026-04-30T09:00:00.000Z",
        "date_debut": "2026-09-01T00:00:00.000Z",
        "romes": ["M1403"],
        "description": "Pipelines de données.",
    },
]


def _passage(identifiant, rang):
    offre = next(offre for offre in OFFRES if offre["id_offre"] == identifiant)
    return {
        "id_offre": identifiant,
        "texte": f"Passage {rang} de {identifiant}",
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
        return self.reponses.pop(0)


def _client(*textes, usage=None):
    return FauxClient(
        [
            ReponseChat(
                texte=texte,
                usage=usage or {"prompt_tokens": 10, "completion_tokens": 5},
            )
            for texte in textes
        ]
    )


def test_prompt_base_contient_les_regles():
    assert "maximum 5 offres" in PROMPT_BASE
    assert "[ID_OFFRE]" in PROMPT_BASE
    assert "Je ne sais pas" in PROMPT_BASE
    assert "UNE seule question de clarification" in PROMPT_BASE


def test_n0_ne_lit_ni_offres_ni_index():
    class IndexInterdit(FauxIndex):
        def rechercher(self, *args, **kwargs):
            raise AssertionError("N0 ne doit pas appeler l'index")

    client = _client("Réponse seule [corpus:A].")
    assistant = AssistantAlternance(OFFRES, client, IndexInterdit([]))

    reponse = assistant.repondre("Bonjour", "CV de test", "N0")

    assert reponse.offres == []
    assert reponse.ids_retrouves == []
    assert reponse.etapes == [{"etape": "reponse"}]
    assert reponse.citations == ["corpus:A"]
    assert client.appels[0]["messages"][0] == {
        "role": "system",
        "content": PROMPT_BASE,
    }
    assert "Aucune offre" in client.appels[0]["messages"][1]["content"]


def test_n1_recherche_cv_deduit_et_metadonnees():
    index = FauxIndex(
        [_passage("corpus:A", 1), _passage("corpus:B", 2), _passage("corpus:A", 3)]
    )
    client = _client("24 mois [corpus:B].")
    assistant = AssistantAlternance(OFFRES, client, index)

    reponse = assistant.repondre(
        "Quelle durée ?", "Camille, Master informatique", "N1"
    )

    assert [offre["id_offre"] for offre in reponse.offres] == ["corpus:A", "corpus:B"]
    assert reponse.ids_retrouves == ["corpus:A", "corpus:B"]
    assert len(reponse.offres[0]["passages"]) == 2
    assert reponse.citations == ["corpus:B"]
    assert index.requetes == [
        {
            "question": "Quelle durée ?\nCamille, Master informatique",
            "k": 20,
            "top": 20,
        }
    ]
    contenu = client.appels[0]["messages"][1]["content"]
    assert "Apprentissage" in contenu
    assert "['Apprentissage']" not in contenu
    assert "Master (niveau 7)" in contenu
    assert '"mode_travail": "présentiel"' in contenu
    assert '"duree_mois": 12' in contenu
    assert '"departement": "92"' in contenu
    assert '"date_publication": "2026-05-12"' in contenu
    assert '"date_debut": "2026-09-01"' in contenu
    assert '"romes": "M1805, M1802"' in contenu
    assert '"romes": "M1403"' in contenu
    assert "Passage 3 de corpus:A" in contenu
    assert client.appels[0]["messages"][0]["content"] == PROMPT_BASE


def test_n1_plafonne_a_cinq_offres():
    offres = []
    passages = []
    for numero in range(8):
        offre = dict(OFFRES[0])
        offre["id_offre"] = f"corpus:{numero}"
        offres.append(offre)
        passages.append(
            {
                "id_offre": f"corpus:{numero}",
                "texte": f"Passage {numero} de corpus:{numero}",
                "titre": "Data Analyst",
                "entreprise": "Alpha",
                "lieu": "Nanterre",
                "url": "https://exemple.test/a",
                "source": "test",
            }
        )
    client = _client("Réponse.")
    assistant = AssistantAlternance(offres, client, FauxIndex(passages))

    reponse = assistant.repondre("Question", "CV", "N1")

    assert len(reponse.offres) == 5
    assert len(reponse.ids_retrouves) == 5


def test_n3_rerange_et_additionne_les_tokens():
    index = FauxIndex([_passage("corpus:A", 1), _passage("corpus:B", 2)])
    client = FauxClient(
        [
            ReponseChat(
                texte='["corpus:B", "corpus:A"]',
                usage={"prompt_tokens": 3, "completion_tokens": 1},
            ),
            ReponseChat(
                texte="La meilleure est [corpus:B].",
                usage={"prompt_tokens": 10, "completion_tokens": 5},
            ),
        ]
    )
    assistant = AssistantAlternance(OFFRES, client, index)

    reponse = assistant.repondre("Quelle offre ?", "CV", "N3")

    assert [offre["id_offre"] for offre in reponse.offres] == ["corpus:B", "corpus:A"]
    assert reponse.usage == {"prompt_tokens": 13, "completion_tokens": 6}
    assert reponse.avertissements == []
    assert client.appels[0]["messages"][0]["content"] == PROMPT_RERANK
    assert client.appels[1]["messages"][0]["content"] == PROMPT_BASE
    assert [etape["etape"] for etape in reponse.etapes] == [
        "recherche",
        "reranking",
        "reponse",
    ]
    for appel in client.appels:
        contenu = appel["messages"][1]["content"]
        assert '"date_publication": "2026-05-12"' in contenu
        assert '"romes": "M1805, M1802"' in contenu


def test_n3_repli_rrf_si_sortie_invalide():
    index = FauxIndex([_passage("corpus:A", 1), _passage("corpus:B", 2)])
    client = _client("pas du JSON", "Réponse [corpus:A].")
    assistant = AssistantAlternance(OFFRES, client, index)

    reponse = assistant.repondre("Quelle offre ?", "CV", "N3")

    assert [offre["id_offre"] for offre in reponse.offres] == ["corpus:A", "corpus:B"]
    assert reponse.avertissements[0]["etape"] == "reranking"
    assert "RRF" in reponse.avertissements[0]["message"]


def test_n3_repli_si_identifiant_inconnu():
    index = FauxIndex([_passage("corpus:A", 1), _passage("corpus:B", 2)])
    client = _client('["corpus:A", "inconnu:1"]', "Réponse.")
    assistant = AssistantAlternance(OFFRES, client, index)

    reponse = assistant.repondre("Quelle offre ?", "CV", "N3")

    assert [offre["id_offre"] for offre in reponse.offres] == ["corpus:A", "corpus:B"]
    assert reponse.avertissements


def test_n2_delegue_a_l_agent(monkeypatch):
    appels = []

    class FauxAgent:
        def __init__(self, offres, client, index, texte_cv="", maximum=5):
            appels.append({"offres": offres, "texte_cv": texte_cv})

        def repondre(self, question):
            return ReponseAssistant(
                texte="Agent [corpus:A].",
                niveau="N2",
                ids_retrouves=["corpus:A"],
                offres=[OFFRES[0]],
                outils_utilises=["rechercher_offres"],
            )

    monkeypatch.setattr("alternance_rag.agent.AgentOffres", FauxAgent)
    assistant = AssistantAlternance(OFFRES, _client("inutilisé"), FauxIndex([]))

    reponse = assistant.repondre("Question", "CV", "N2")

    assert reponse.niveau == "N2"
    assert reponse.outils_utilises == ["rechercher_offres"]
    assert appels == [{"offres": OFFRES, "texte_cv": "CV"}]


def test_validation_des_entrees():
    assistant = AssistantAlternance(OFFRES, _client("ok"), FauxIndex([]))

    with pytest.raises(ValueError):
        assistant.repondre("", "CV", "N1")
    with pytest.raises(ValueError):
        assistant.repondre("Question", "CV", "N9")
    with pytest.raises(ValueError):
        assistant.repondre("Question", 42, "N1")


def test_extraire_citations_reconnait_les_ids_et_ignore_le_texte_libre():
    citations = extraire_citations(
        "Voir [corpus:A], [ALT-2026-999] et [présentiel].",
        ["corpus:A"],
    )

    assert citations == ["corpus:A", "ALT-2026-999"]
