import csv
import hashlib
import json
from pathlib import Path

import pytest

import eval as evaluation
from alternance_rag.assistant import ReponseAssistant


def _offre(identifiant):
    return {
        "id_offre": identifiant,
        "titre": f"Titre {identifiant}",
        "entreprise": "Alpha",
        "lieu": "Nanterre",
        "departement": "92",
        "url": f"https://exemple.test/{identifiant}",
        "source": "test",
        "type_contrat": ["Apprentissage"],
        "diplome_requis": "Master",
        "mode_travail": "présentiel",
        "duree_mois": 12,
        "description": "Analyse de données.",
    }


def _ecrire_corpus(chemin, identifiants):
    contenu = "\n".join(
        json.dumps(_offre(identifiant), ensure_ascii=False) for identifiant in identifiants
    )
    chemin.write_text(contenu + "\n", encoding="utf-8")


def _ecrire_cas(chemin, cas):
    chemin.write_text(json.dumps(cas, ensure_ascii=False), encoding="utf-8")


class FauxAssistant:
    def __init__(self, ids=None, texte=None):
        self.ids = ids or ["A"]
        self.texte = texte or "Master [A]."
        self.appels = []

    def repondre(self, question, texte_cv, niveau):
        self.appels.append((question, texte_cv, niveau))
        texte = "Je ne sais pas." if niveau == "N0" else self.texte
        citations = [] if niveau == "N0" else self.ids
        return ReponseAssistant(
            texte=texte,
            niveau=niveau,
            ids_retrouves=citations,
            offres=[_offre(identifiant) for identifiant in citations],
            usage={"prompt_tokens": 3, "completion_tokens": 2},
            citations=citations,
        )


class FauxJuge:
    def __init__(self):
        self.appels = []

    def juger(self, cas, texte, passages):
        self.appels.append({"cas": cas, "texte": texte, "passages": passages})
        return {
            "faits_couverts": list(cas.get("faits_attendus") or []),
            "fidele_passages": 1,
            "abstention": int(bool(cas.get("doit_sabstenir"))),
            "clarification": 1 if cas.get("type") == "ambigus" else 0,
        }


def _cas(identifiant, ids_attendus, type_cas="reponse_documents", **extra):
    cas = {
        "id": identifiant,
        "type": type_cas,
        "question": f"Question {identifiant}",
        "ids_offres_attendus": ids_attendus,
        "faits_attendus": ["Master"],
        "doit_sabstenir": False,
    }
    cas.update(extra)
    return cas


def _lancer(tmp_path, cas, assistant, juge, *options):
    corpus = tmp_path / "offres.jsonl"
    _ecrire_corpus(corpus, ["A", "B"])
    chemin_cas = tmp_path / "cas.json"
    _ecrire_cas(chemin_cas, cas)
    sortie = tmp_path / "results.csv"
    lignes = evaluation.main(
        [
            "--offres",
            str(corpus),
            "--cas",
            str(chemin_cas),
            "--cv",
            str(evaluation.CV_DEFAUT),
            "--sortie",
            str(sortie),
            *options,
        ],
        assistant=assistant,
        juge=juge,
    )
    return lignes, sortie


def test_prompt_juge_documente_equivalence_semantique():
    assert "équivalence sémantique" in evaluation.PROMPT_JUGE
    assert "1er octobre 2026" in evaluation.PROMPT_JUGE
    assert "2026-10-01" in evaluation.PROMPT_JUGE
    assert "formulation canonique" in evaluation.PROMPT_JUGE


def test_matrice_et_colonnes_exactes(tmp_path):
    assistant = FauxAssistant()
    juge = FauxJuge()

    lignes, sortie = _lancer(
        tmp_path,
        [_cas("c1", ["A"]), _cas("c2", ["A"])],
        assistant,
        juge,
        "--executions",
        "3",
        "--niveaux",
        "N0,N1",
        "--limite",
        "2",
    )

    assert len(lignes) == 2 * 2 * 3
    assert list(lignes[0]) == evaluation.COLONNES
    assert all(list(ligne) == evaluation.COLONNES for ligne in lignes)
    assert evaluation.COLONNES.index("reponse") == evaluation.COLONNES.index("reussi") + 1
    assert {ligne["run"] for ligne in lignes} == {1, 2, 3}
    assert len(lignes) == len(assistant.appels)

    with sortie.open(encoding="utf-8", newline="") as flux:
        lecteur = csv.DictReader(flux)
        assert lecteur.fieldnames == evaluation.COLONNES
        assert len(list(lecteur)) == len(lignes)

    par_niveau = {ligne["niveau"] for ligne in lignes}
    assert par_niveau == {"N0", "N1"}
    n0 = next(ligne for ligne in lignes if ligne["niveau"] == "N0")
    n1 = next(ligne for ligne in lignes if ligne["niveau"] == "N1")
    assert n0["recall_5"] == 0.0
    assert n1["recall_5"] == 1.0
    assert n1["ids_retrouves"] == "A"
    assert n1["ids_attendus"] == "A"
    assert n1["citations"] == "A"
    assert n1["precision_citations"] == 1.0
    assert n1["tokens_entree"] == 3
    assert n1["tokens_sortie"] == 2
    assert n1["reponse"] == "Master [A]."
    assert n1["reussi"] == 1
    assert all(appel["passages"] == [] for appel in juge.appels[:3])


def test_recall_5_utilise_les_offres_retenues(tmp_path):
    assistant = FauxAssistant(ids=["A"])
    lignes, _ = _lancer(
        tmp_path,
        [_cas("c1", ["A", "B"])],
        assistant,
        FauxJuge(),
        "--executions",
        "1",
        "--niveaux",
        "N1",
    )

    assert len(lignes) == 1
    assert lignes[0]["recall_5"] == 0.5
    assert lignes[0]["reussi"] == 0


def test_abstention_justifiee(tmp_path):
    cas = _cas("c1", [], type_cas="sans_reponse", doit_sabstenir=True)

    class AssistantAbstention(FauxAssistant):
        def repondre(self, question, texte_cv, niveau):
            return ReponseAssistant(
                texte="Je ne sais pas.",
                niveau=niveau,
                ids_retrouves=[],
                offres=[],
                citations=[],
            )

    lignes, _ = _lancer(
        tmp_path,
        [cas],
        AssistantAbstention(),
        FauxJuge(),
        "--executions",
        "1",
        "--niveaux",
        "N1",
    )

    assert lignes[0]["abstention_observee"] == 1
    assert lignes[0]["abstention_attendue"] == 1
    assert lignes[0]["abstention_justifiee"] == 1
    assert lignes[0]["fidele_passages"] == 1
    assert lignes[0]["reussi"] == 1

    class JugeInfidele(FauxJuge):
        def juger(self, cas, texte, passages):
            resultat = super().juger(cas, texte, passages)
            resultat["fidele_passages"] = 0
            return resultat

    lignes, _ = _lancer(
        tmp_path,
        [cas],
        AssistantAbstention(),
        JugeInfidele(),
        "--executions",
        "1",
        "--niveaux",
        "N1",
    )

    assert lignes[0]["abstention_observee"] == 1
    assert lignes[0]["fidele_passages"] == 0
    assert lignes[0]["reussi"] == 0


def test_reponse_brute_conserve_les_sauts_de_ligne(tmp_path):
    texte = "Ligne 1 [A].\nLigne 2."
    lignes, sortie = _lancer(
        tmp_path,
        [_cas("c1", ["A"])],
        FauxAssistant(texte=texte),
        FauxJuge(),
        "--executions",
        "1",
        "--niveaux",
        "N1",
    )

    assert lignes[0]["reponse"] == texte
    with sortie.open(encoding="utf-8", newline="") as flux:
        ligne = next(csv.DictReader(flux))
    assert ligne["reponse"] == texte


def test_citation_synthetique_inconnue_penalisee(tmp_path):
    lignes, _ = _lancer(
        tmp_path,
        [_cas("c1", ["A"])],
        FauxAssistant(texte="Master [A] et [ALT-2026-999]."),
        FauxJuge(),
        "--executions",
        "1",
        "--niveaux",
        "N1",
    )

    assert lignes[0]["citations"] == "A|ALT-2026-999"
    assert lignes[0]["precision_citations"] == 0.5
    assert lignes[0]["reussi"] == 0


def test_empreintes_sha256_des_fichiers_utilises(tmp_path):
    _, sortie = _lancer(
        tmp_path,
        [_cas("c1", ["A"])],
        FauxAssistant(),
        FauxJuge(),
        "--executions",
        "1",
        "--niveaux",
        "N0",
    )

    compagnon = Path(str(sortie) + ".empreintes.json")
    donnees = json.loads(compagnon.read_text(encoding="utf-8"))
    assert donnees["algorithme"] == "sha256"
    assert set(donnees["fichiers"]) == {"offres", "cas", "cv"}
    attendus = {
        "offres": tmp_path / "offres.jsonl",
        "cas": tmp_path / "cas.json",
        "cv": Path(evaluation.CV_DEFAUT),
    }
    for nom, chemin in attendus.items():
        assert donnees["fichiers"][nom]["sha256"] == hashlib.sha256(
            chemin.read_bytes()
        ).hexdigest()
        assert donnees["fichiers"][nom]["chemin"]


def test_arret_sans_fichier_si_le_modele_echoue(tmp_path):
    class AssistantEnPanne:
        def repondre(self, *args, **kwargs):
            raise RuntimeError("réseau indisponible")

    corpus = tmp_path / "offres.jsonl"
    _ecrire_corpus(corpus, ["A"])
    chemin_cas = tmp_path / "cas.json"
    _ecrire_cas(chemin_cas, [_cas("c1", ["A"])])
    sortie = tmp_path / "results.csv"

    with pytest.raises(SystemExit, match="réseau indisponible"):
        evaluation.main(
            [
                "--offres",
                str(corpus),
                "--cas",
                str(chemin_cas),
                "--cv",
                str(evaluation.CV_DEFAUT),
                "--sortie",
                str(sortie),
            ],
            assistant=AssistantEnPanne(),
            juge=FauxJuge(),
        )

    assert not sortie.exists()
    assert not Path(str(sortie) + ".empreintes.json").exists()


def test_jugement_json_strict():
    with pytest.raises(ValueError):
        evaluation._lire_jugement("pas du json", ["Master"])
    with pytest.raises(ValueError):
        evaluation._lire_jugement(
            '{"faits_couverts": [], "fidele_passages": 2, '
            '"abstention": 0, "clarification": 0}',
            ["Master"],
        )
    with pytest.raises(ValueError):
        evaluation._lire_jugement(
            '{"faits_couverts": "Master", "fidele_passages": 1, '
            '"abstention": 0, "clarification": 0}',
            ["Master"],
        )
    resultat = evaluation._lire_jugement(
        '```json\n{"faits_couverts": ["Master"], "fidele_passages": 1, '
        '"abstention": 0, "clarification": 0}\n```',
        ["Master"],
    )
    assert resultat == {
        "faits_couverts": ["Master"],
        "fidele_passages": 1,
        "abstention": 0,
        "clarification": 0,
    }
