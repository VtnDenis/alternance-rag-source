import json
from pathlib import Path

import pytest

from alternance_rag.offres import (
    dedupliquer_offres,
    ecrire_jsonl,
    extraire_departement,
    lire_jsonl,
    normaliser_offre,
    valider_offre,
)

FIXTURE = Path(__file__).parent / "fixtures" / "reponse_lba.json"


def _offres_brutes():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["jobs"]


def test_normalisation_offre_complete():
    offre = normaliser_offre(_offres_brutes()[0])

    assert offre["id_offre"] == "France Travail:b16a546a-e61f-4028-b5a3-1a7bbfaa4e3d"
    assert offre["titre"] == "Data Scientist en alternance"
    assert offre["entreprise"] == "Atelier Datafiction"
    assert offre["lieu"] == "20 AVENUE DE SEGUR 75007 PARIS"
    assert offre["departement"] == "75"
    assert offre["longitude"] == pytest.approx(2.308628)
    assert offre["latitude"] == pytest.approx(48.850699)
    assert offre["type_contrat"] == ["Apprentissage"]
    assert offre["mode_travail"] == "hybride"
    assert offre["date_publication"] == "2026-05-12T08:00:00.000Z"
    assert offre["date_debut"] == "2026-09-01T00:00:00.000Z"
    assert offre["duree_mois"] == 24
    assert offre["niveau_diplome"] == "Master"
    assert offre["niveau_diplome_europeen"] == "7"
    assert offre["romes"] == ["M1805", "M1802"]
    assert offre["url"] == "https://exemple.invalid/postuler/b16a546a"
    assert offre["source"] == "France Travail"
    assert offre["siret"] == "13002526500013"
    assert valider_offre(offre) == []


def test_normalisation_champs_absents_et_repli_entreprise():
    offre = normaliser_offre(_offres_brutes()[1])

    assert offre["id_offre"] == "offres_emploi_lba:offre-42"
    assert offre["entreprise"] == "Nuage Boréal"
    assert offre["departement"] == "974"
    assert offre["latitude"] == pytest.approx(-20.88)
    assert offre["longitude"] == pytest.approx(55.45)
    assert offre["mode_travail"] == "télétravail"
    assert offre["date_publication"] is None
    assert offre["niveau_diplome"] is None
    assert offre["siret"] is None


def test_identifiant_stable_et_distinct_par_partenaire():
    brute = _offres_brutes()[0]
    assert normaliser_offre(brute)["id_offre"] == normaliser_offre(brute)["id_offre"]

    autre = json.loads(json.dumps(brute))
    autre["identifier"]["partner_label"] = "Autre partenaire"
    assert normaliser_offre(autre)["id_offre"] != normaliser_offre(brute)["id_offre"]


def test_refus_offre_sans_identifiant():
    with pytest.raises(ValueError, match="identifiant"):
        normaliser_offre({"identifier": {}, "offer": {"title": "Sans identifiant"}})


def test_validation_signale_les_champs_manquants():
    erreurs = valider_offre({"id_offre": "", "titre": "", "latitude": "48.8"})

    assert any("id_offre" in erreur for erreur in erreurs)
    assert any("titre" in erreur for erreur in erreurs)
    assert any("latitude" in erreur for erreur in erreurs)


@pytest.mark.parametrize(
    ("adresse", "attendu"),
    [
        ("20 AVENUE DE SEGUR 75007 PARIS", "75"),
        ("12 RUE DES TESTS 97400 SAINT-DENIS", "974"),
        ("1 PLACE DE LA MAIRIE 20000 AJACCIO", "2A"),
        ("2 RUE DU PORT 20200 BASTIA", "2B"),
        ("Adresse sans code postal", None),
        (None, None),
    ],
)
def test_extraire_departement(adresse, attendu):
    assert extraire_departement(adresse) == attendu


def test_ecriture_et_relecture_jsonl(tmp_path):
    offres = [normaliser_offre(brute) for brute in _offres_brutes()]
    chemin = tmp_path / "offres.jsonl"

    assert ecrire_jsonl(offres, chemin) == 2
    assert lire_jsonl(chemin) == offres


def test_lecture_jsonl_refuse_une_ligne_invalide(tmp_path):
    chemin = tmp_path / "offres.jsonl"
    chemin.write_text('{"id_offre": "a"}\n{pas du json}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="Ligne 2"):
        lire_jsonl(chemin)


def test_lecture_jsonl_refuse_un_fichier_absent(tmp_path):
    with pytest.raises(FileNotFoundError, match="introuvable"):
        lire_jsonl(tmp_path / "absent.jsonl")


def test_deduplication_conserve_l_ordre():
    offres = [
        {"id_offre": "a", "titre": "A"},
        {"id_offre": "b", "titre": "B"},
        {"id_offre": "a", "titre": "A bis"},
    ]

    assert dedupliquer_offres(offres) == [
        {"id_offre": "a", "titre": "A"},
        {"id_offre": "b", "titre": "B"},
    ]
