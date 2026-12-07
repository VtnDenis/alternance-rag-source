import pytest

from alternance_rag.metriques import (
    CHAMPS_MANQUANTS,
    agreger_par_niveau,
    pass_3,
    precision_citations,
    recall_at_k,
    taux_abstention,
)


def _ligne(
    niveau: str,
    cas_id: str,
    type_cas: str,
    run: int,
    reussi: object,
    **valeurs: object,
) -> dict:
    """Construit une ligne proche de csv.DictReader (valeurs texte)."""
    ligne = {
        "niveau": niveau,
        "cas_id": cas_id,
        "type_cas": type_cas,
        "run": str(run),
        "reussi": str(reussi),
        "recall_5": "",
        "faits_attendus": "",
        "faits_couverts": "",
        "citations": "",
        "precision_citations": "",
        "fidele_passages": "",
        "abstention_observee": "0",
        "abstention_attendue": "0",
        "abstention_justifiee": "",
        "tokens_entree": "",
        "tokens_sortie": "",
        "latence_s": "",
        "commentaire": "",
    }
    ligne.update({cle: str(valeur) for cle, valeur in valeurs.items()})
    return ligne


def test_recall_at_k_calcule_sur_le_top_k():
    assert recall_at_k(["a", "b", "c"], ["a", "c"], 2) == pytest.approx(0.5)
    assert recall_at_k(["a", "b", "c"], ["a", "c"], 3) == pytest.approx(1.0)


def test_recall_at_k_ignore_l_ordre_et_les_doublons():
    assert recall_at_k(["b", "a", "a"], ["a", "b"], 2) == pytest.approx(1.0)


def test_recall_at_k_sans_resultat():
    assert recall_at_k([], ["a"], 5) == 0.0
    assert recall_at_k(["a"], ["b"], 5) == 0.0


def test_recall_at_k_refuse_un_cas_sans_attendu():
    with pytest.raises(ValueError, match="sans identifiant attendu"):
        recall_at_k(["a"], [], 5)


@pytest.mark.parametrize("k", [0, -1, True, 1.5])
def test_recall_at_k_refuse_un_k_invalide(k):
    with pytest.raises(ValueError, match="strictement positif"):
        recall_at_k(["a"], ["a"], k)


def test_pass_3_exige_trois_reussites():
    assert pass_3([True, True, True]) is True
    assert pass_3([True, False, True]) is False
    assert pass_3([False, False, False]) is False


@pytest.mark.parametrize("succes", [[], [True], [True, True], [True] * 4])
def test_pass_3_refuse_un_nombre_de_runs_incorrect(succes):
    with pytest.raises(ValueError, match="trois"):
        pass_3(succes)


def test_taux_abstention_distingue_a_raison_et_a_tort():
    resultat = taux_abstention(
        [True, True, False, False, False],
        [True, False, True, False, False],
    )

    assert resultat["total"] == 5
    assert resultat["abstentions"] == 2
    assert resultat["a_raison"] == 1
    assert resultat["a_tort"] == 1
    assert resultat["taux_abstention"] == pytest.approx(0.4)
    assert resultat["taux_abstention_correcte"] == pytest.approx(0.5)
    assert resultat["taux_abstention_a_tort"] == pytest.approx(1 / 3)


def test_taux_abstention_listes_vides():
    resultat = taux_abstention([], [])

    assert resultat["total"] == 0
    assert resultat["abstentions"] == 0
    assert resultat["taux_abstention"] == 0.0
    assert resultat["taux_abstention_correcte"] == 0.0
    assert resultat["taux_abstention_a_tort"] == 0.0


def test_taux_abstention_sans_cas_sans_reponse():
    resultat = taux_abstention([False, False], [False, False])

    assert resultat["taux_abstention"] == 0.0
    assert resultat["taux_abstention_correcte"] == 0.0
    assert resultat["taux_abstention_a_tort"] == 0.0


def test_taux_abstention_refuse_des_listes_de_longueurs_differentes():
    with pytest.raises(ValueError, match="même longueur"):
        taux_abstention([True], [True, False])


def test_precision_citations_accepte_les_alternatives():
    assert precision_citations(
        ["o1", "o2", "o3"], ["o1"], ["o2"]
    ) == pytest.approx(2 / 3)
    assert precision_citations(["o1"], ["o1"]) == pytest.approx(1.0)


def test_precision_citations_sans_citation_ou_invalide():
    assert precision_citations([], ["o1"]) == 0.0
    assert precision_citations(["x"], ["o1"]) == 0.0


def test_precision_citations_deduplique():
    assert precision_citations(["x", "x", "o1"], ["o1"]) == pytest.approx(0.5)


def test_agreger_par_niveau_sur_le_schema_csv_realiste():
    lignes = [
        _ligne(
            "N1",
            "doc-01",
            "reponse_documents",
            1,
            1,
            recall_5=1.0,
            faits_attendus="f1|f2",
            faits_couverts="f1|f2",
            precision_citations=1.0,
            fidele_passages=1,
            tokens_entree=100,
            tokens_sortie=10,
            latence_s=1.0,
        ),
        _ligne(
            "N1",
            "doc-01",
            "reponse_documents",
            2,
            1,
            recall_5=0.5,
            faits_attendus="f1|f2",
            faits_couverts="f1",
            precision_citations=0.5,
            fidele_passages=1,
            tokens_entree=200,
            tokens_sortie=20,
            latence_s=2.0,
        ),
        _ligne(
            "N1",
            "doc-01",
            "reponse_documents",
            3,
            0,
            recall_5=0.5,
            faits_attendus="f1|f2",
            faits_couverts="f1",
            precision_citations=0.0,
            fidele_passages=0,
            tokens_entree=300,
            tokens_sortie=30,
            latence_s=3.0,
        ),
        _ligne(
            "N1",
            "multi-01",
            "multi_etapes",
            1,
            1,
            recall_5=1.0,
            faits_attendus="f3",
            faits_couverts="f3",
            precision_citations=1.0,
            fidele_passages=1,
            tokens_entree=50,
            tokens_sortie=5,
            latence_s=0.5,
        ),
        _ligne(
            "N1",
            "multi-01",
            "multi_etapes",
            2,
            1,
            recall_5=1.0,
            faits_attendus="f3",
            faits_couverts="f3",
            precision_citations=1.0,
            fidele_passages=1,
            tokens_entree=60,
            tokens_sortie=6,
            latence_s=0.6,
        ),
        _ligne(
            "N1",
            "multi-01",
            "multi_etapes",
            3,
            1,
            recall_5=1.0,
            faits_attendus="f3",
            faits_couverts="f3",
            precision_citations=1.0,
            fidele_passages=1,
            tokens_entree=70,
            tokens_sortie=7,
            latence_s=0.7,
        ),
        _ligne(
            "N0",
            "abs-01",
            "sans_reponse",
            1,
            1,
            abstention_observee=1,
            abstention_attendue=1,
            tokens_entree=10,
            tokens_sortie=1,
            latence_s=0.1,
        ),
        _ligne(
            "N0",
            "abs-01",
            "sans_reponse",
            2,
            1,
            abstention_observee=1,
            abstention_attendue=1,
            tokens_entree=20,
            tokens_sortie=2,
            latence_s=0.2,
        ),
        _ligne(
            "N0",
            "abs-01",
            "sans_reponse",
            3,
            0,
            abstention_observee=0,
            abstention_attendue=1,
            tokens_entree=30,
            tokens_sortie=3,
            latence_s=0.3,
        ),
        _ligne(
            "N0",
            "doc-02",
            "reponse_documents",
            1,
            1,
            recall_5=0.0,
            faits_attendus="f1|f2",
            precision_citations=0.0,
            fidele_passages=0,
            tokens_entree=40,
            tokens_sortie=4,
            latence_s=0.4,
        ),
        _ligne(
            "N0",
            "doc-02",
            "reponse_documents",
            2,
            1,
            recall_5=0.5,
            faits_attendus="f1|f2",
            faits_couverts="f1",
            precision_citations=1.0,
            fidele_passages=1,
            tokens_entree=50,
            tokens_sortie=5,
            latence_s=0.5,
        ),
        _ligne(
            "N0",
            "doc-02",
            "reponse_documents",
            3,
            1,
            recall_5=1.0,
            faits_attendus="f1|f2",
            faits_couverts="f1|f2",
            precision_citations=1.0,
            fidele_passages=1,
            tokens_entree=60,
            tokens_sortie=6,
            latence_s=0.6,
        ),
    ]

    agregats = agreger_par_niveau(lignes)
    assert set(agregats) == {"N0", "N1"}

    n1 = agregats["N1"]
    assert n1["executions"] == 6
    assert n1["cas"] == 2
    assert n1["cas_complets"] == 2
    assert n1["cas_incomplets"] == 0
    assert n1["executions_reussies"] == 5
    assert n1["taux_reussite_executions"] == pytest.approx(5 / 6)
    assert n1["cas_pass_3"] == 1
    assert n1["cas_pass_3_evalues"] == 2
    assert n1["cas_pass_3_non_evalues"] == 0
    assert n1["taux_pass_3"] == pytest.approx(0.5)
    assert n1["recall_5_moyen"] == pytest.approx(5 / 6)
    assert n1["exactitude_moyenne"] == pytest.approx(5 / 6)
    assert n1["precision_citations_moyenne"] == pytest.approx(0.75)
    assert n1["fidelite_moyenne"] == pytest.approx(5 / 6)
    assert n1["abstentions_observees"] == 0
    assert n1["abstentions_attendues"] == 0
    assert n1["abstentions_a_raison"] == 0
    assert n1["abstentions_a_tort"] == 0
    assert n1["taux_abstention"] == 0.0
    assert n1["taux_abstention_correcte"] is None
    assert n1["taux_abstention_a_tort"] == 0.0
    assert n1["tokens_entree_moyens"] == pytest.approx(130.0)
    assert n1["tokens_sortie_moyens"] == pytest.approx(13.0)
    assert n1["latence_moyenne_s"] == pytest.approx(1.3)
    assert n1["executions_avec_valeur"] == {
        "reussi": 6,
        "recall_5": 6,
        "exactitude": 6,
        "precision_citations": 6,
        "fidelite": 6,
        "abstention": 6,
        "tokens_entree": 6,
        "tokens_sortie": 6,
        "latence_s": 6,
    }
    assert n1["valeurs_manquantes"] == {
        champ: 0 for champ in CHAMPS_MANQUANTS
    }

    n0 = agregats["N0"]
    assert n0["executions"] == 6
    assert n0["cas"] == 2
    assert n0["cas_complets"] == 2
    assert n0["cas_incomplets"] == 0
    assert n0["executions_reussies"] == 5
    assert n0["taux_reussite_executions"] == pytest.approx(5 / 6)
    assert n0["cas_pass_3"] == 1
    assert n0["cas_pass_3_evalues"] == 2
    assert n0["cas_pass_3_non_evalues"] == 0
    assert n0["taux_pass_3"] == pytest.approx(0.5)
    assert n0["recall_5_moyen"] == pytest.approx(0.5)
    assert n0["exactitude_moyenne"] == pytest.approx(0.5)
    assert n0["precision_citations_moyenne"] == pytest.approx(2 / 3)
    assert n0["fidelite_moyenne"] == pytest.approx(2 / 3)
    assert n0["abstentions_observees"] == 2
    assert n0["abstentions_attendues"] == 3
    assert n0["abstentions_a_raison"] == 2
    assert n0["abstentions_a_tort"] == 0
    assert n0["taux_abstention"] == pytest.approx(2 / 6)
    assert n0["taux_abstention_correcte"] == pytest.approx(2 / 3)
    assert n0["taux_abstention_a_tort"] == 0.0
    assert n0["tokens_entree_moyens"] == pytest.approx(35.0)
    assert n0["tokens_sortie_moyens"] == pytest.approx(3.5)
    assert n0["latence_moyenne_s"] == pytest.approx(0.35)
    assert n0["executions_avec_valeur"] == {
        "reussi": 6,
        "recall_5": 3,
        "exactitude": 3,
        "precision_citations": 3,
        "fidelite": 3,
        "abstention": 6,
        "tokens_entree": 6,
        "tokens_sortie": 6,
        "latence_s": 6,
    }
    assert n0["valeurs_manquantes"] == {
        champ: 0 for champ in CHAMPS_MANQUANTS
    }


def test_agreger_par_niveau_ne_compte_pas_un_cas_incomplet_dans_pass_3():
    agregat = agreger_par_niveau(
        [
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                1,
                1,
                recall_5=1.0,
                faits_attendus="f1",
                faits_couverts="f1",
                precision_citations=1.0,
                fidele_passages=1,
                tokens_entree=10,
                tokens_sortie=1,
                latence_s=0.1,
            ),
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                2,
                0,
                recall_5=0.0,
                faits_attendus="f1",
                precision_citations=0.0,
                fidele_passages=0,
                tokens_entree=20,
                tokens_sortie=2,
                latence_s=0.2,
            ),
        ]
    )["N1"]

    assert agregat["executions"] == 2
    assert agregat["cas"] == 1
    assert agregat["cas_complets"] == 0
    assert agregat["cas_incomplets"] == 1
    assert agregat["cas_pass_3_evalues"] == 0
    assert agregat["cas_pass_3_non_evalues"] == 0
    assert agregat["taux_pass_3"] is None
    assert agregat["recall_5_moyen"] == pytest.approx(0.5)
    assert agregat["executions_avec_valeur"] == {
        "reussi": 2,
        "recall_5": 2,
        "exactitude": 2,
        "precision_citations": 2,
        "fidelite": 2,
        "abstention": 2,
        "tokens_entree": 2,
        "tokens_sortie": 2,
        "latence_s": 2,
    }


def test_pass_3_exige_trois_runs_distincts():
    agregat = agreger_par_niveau(
        [
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                1,
                1,
                recall_5=1.0,
                faits_attendus="f1",
                faits_couverts="f1",
                precision_citations=1.0,
                fidele_passages=1,
                tokens_entree=10,
                tokens_sortie=1,
                latence_s=0.1,
            ),
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                1,
                1,
                recall_5=1.0,
                faits_attendus="f1",
                faits_couverts="f1",
                precision_citations=1.0,
                fidele_passages=1,
                tokens_entree=10,
                tokens_sortie=1,
                latence_s=0.1,
            ),
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                2,
                1,
                recall_5=1.0,
                faits_attendus="f1",
                faits_couverts="f1",
                precision_citations=1.0,
                fidele_passages=1,
                tokens_entree=10,
                tokens_sortie=1,
                latence_s=0.1,
            ),
        ]
    )["N1"]

    assert agregat["cas_complets"] == 0
    assert agregat["cas_incomplets"] == 1
    assert agregat["cas_pass_3_evalues"] == 0
    assert agregat["taux_pass_3"] is None


def test_agreger_par_niveau_compte_les_valeurs_manquantes():
    agregat = agreger_par_niveau(
        [
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                1,
                "",
                faits_attendus="f1",
            ),
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                2,
                1,
                recall_5=1.0,
                faits_attendus="f1",
                faits_couverts="f1",
                precision_citations=1.0,
                fidele_passages=1,
                tokens_entree=10,
                tokens_sortie=1,
                latence_s=0.1,
            ),
            _ligne(
                "N1",
                "doc-01",
                "reponse_documents",
                3,
                1,
                recall_5=1.0,
                faits_attendus="f1",
                faits_couverts="f1",
                precision_citations=1.0,
                fidele_passages=1,
                tokens_entree=10,
                tokens_sortie=1,
                latence_s=0.1,
            ),
        ]
    )["N1"]

    assert agregat["cas_complets"] == 1
    assert agregat["cas_pass_3_evalues"] == 0
    assert agregat["cas_pass_3_non_evalues"] == 1
    assert agregat["taux_pass_3"] is None
    assert agregat["taux_reussite_executions"] == 1.0
    assert agregat["recall_5_moyen"] == pytest.approx(1.0)
    assert agregat["exactitude_moyenne"] == pytest.approx(2 / 3)
    assert agregat["precision_citations_moyenne"] == pytest.approx(1.0)
    assert agregat["fidelite_moyenne"] == pytest.approx(1.0)
    assert agregat["tokens_entree_moyens"] == pytest.approx(10.0)
    assert agregat["tokens_sortie_moyens"] == pytest.approx(1.0)
    assert agregat["latence_moyenne_s"] == pytest.approx(0.1)
    assert agregat["executions_avec_valeur"] == {
        "reussi": 2,
        "recall_5": 2,
        "exactitude": 3,
        "precision_citations": 2,
        "fidelite": 2,
        "abstention": 3,
        "tokens_entree": 2,
        "tokens_sortie": 2,
        "latence_s": 2,
    }
    assert agregat["valeurs_manquantes"] == {
        "run": 0,
        "reussi": 1,
        "recall_5": 1,
        "exactitude": 0,
        "precision_citations": 1,
        "fidelite": 1,
        "abstention": 0,
        "tokens_entree": 1,
        "tokens_sortie": 1,
        "latence_s": 1,
    }


def test_agreger_par_niveau_liste_vide():
    assert agreger_par_niveau([]) == {}


def test_agreger_par_niveau_refuse_les_lignes_invalides():
    with pytest.raises(ValueError, match="niveau"):
        agreger_par_niveau([_ligne("", "doc-01", "reponse_documents", 1, 1)])
    with pytest.raises(ValueError, match="cas_id"):
        agreger_par_niveau([_ligne("N1", "", "reponse_documents", 1, 1)])
    with pytest.raises(ValueError, match="Type de cas"):
        agreger_par_niveau([_ligne("N1", "doc-01", "inconnu", 1, 1)])
    with pytest.raises(ValueError, match="recall_5"):
        agreger_par_niveau(
            [
                _ligne(
                    "N1",
                    "doc-01",
                    "reponse_documents",
                    1,
                    1,
                    recall_5="abc",
                )
            ]
        )
