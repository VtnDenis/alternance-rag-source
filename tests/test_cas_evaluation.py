import json
import re
from collections import Counter
from pathlib import Path

import pytest

from alternance_rag.offres import lire_jsonl

RACINE = Path(__file__).resolve().parents[1]
CHEMIN_CAS = RACINE / "donnees" / "evaluation" / "cas.json"
CHEMIN_OFFRES = RACINE / "donnees" / "exemples" / "offres.jsonl"

COMPTES_ATTENDUS = {
    "reponse_documents": 20,
    "multi_etapes": 10,
    "sans_reponse": 5,
    "ambigus": 5,
}
CHAMPS_COMMUNS = {
    "id",
    "type",
    "question",
    "ids_offres_attendus",
    "faits_attendus",
    "doit_sabstenir",
}


@pytest.fixture(scope="module")
def cas():
    return json.loads(CHEMIN_CAS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def offres():
    return lire_jsonl(CHEMIN_OFFRES)


def test_comptes_et_identifiants(cas):
    assert len(cas) == 40
    assert Counter(case["type"] for case in cas) == COMPTES_ATTENDUS

    identifiants = [case["id"] for case in cas]
    assert len(identifiants) == len(set(identifiants))
    assert all(re.fullmatch(r"(doc|multi|abs|amb)-\d{2}", identifiant) for identifiant in identifiants)
    assert len({case["question"] for case in cas}) == 40


def test_structure_des_cas(cas):
    for case in cas:
        assert set(case) >= CHAMPS_COMMUNS
        assert isinstance(case["question"], str) and case["question"].strip()
        assert isinstance(case["ids_offres_attendus"], list)
        assert isinstance(case["faits_attendus"], list)
        assert isinstance(case["doit_sabstenir"], bool)
        assert all(
            isinstance(identifiant, str) and identifiant.strip()
            for identifiant in case["ids_offres_attendus"]
        )
        assert all(
            isinstance(fait, str) and fait.strip() for fait in case["faits_attendus"]
        )


def test_ids_d_offres_attendus_existent(cas, offres):
    ids_corpus = {offre["id_offre"] for offre in offres}

    for case in cas:
        assert set(case["ids_offres_attendus"]) <= ids_corpus, case["id"]


def test_cas_documentaires_et_multi_etapes(cas):
    for case in cas:
        if case["type"] not in {"reponse_documents", "multi_etapes"}:
            continue
        assert case["ids_offres_attendus"], case["id"]
        assert case["faits_attendus"], case["id"]
        assert case["doit_sabstenir"] is False, case["id"]

    for case in cas:
        if case["type"] != "multi_etapes":
            continue
        operations = case.get("operations_attendues")
        assert isinstance(operations, list) and len(operations) >= 2, case["id"]
        assert all(isinstance(operation, str) and operation.strip() for operation in operations)


def test_cas_sans_reponse(cas):
    for case in cas:
        if case["type"] != "sans_reponse":
            continue
        assert case["ids_offres_attendus"] == [], case["id"]
        assert case["doit_sabstenir"] is True, case["id"]
        assert case["faits_attendus"] == [], case["id"]


def test_cas_ambigus(cas):
    for case in cas:
        if case["type"] != "ambigus":
            continue
        assert case["ids_offres_attendus"] == [], case["id"]
        assert case["doit_sabstenir"] is False, case["id"]
        clarification = case.get("clarification_attendue")
        assert isinstance(clarification, str) and clarification.strip(), case["id"]


def test_les_cas_documentaires_couvrent_toutes_les_offres(cas, offres):
    ids_attendus = {
        identifiant
        for case in cas
        if case["type"] == "reponse_documents"
        for identifiant in case["ids_offres_attendus"]
    }

    assert ids_attendus == {offre["id_offre"] for offre in offres}
