from pathlib import Path

from alternance_rag.offres import lire_jsonl, valider_offre
from collecter_offres import main

CORPUS = Path(__file__).resolve().parent.parent / "donnees" / "exemples" / "offres.jsonl"


def test_corpus_synthetique_valide_et_unique():
    offres = lire_jsonl(CORPUS)

    assert len(offres) == 12
    assert len({offre["id_offre"] for offre in offres}) == 12
    assert all(valider_offre(offre) == [] for offre in offres)
    assert all(offre["source"] == "corpus_synthetique" for offre in offres)


def test_cli_mode_snapshot(tmp_path, capsys):
    sortie = tmp_path / "sortie.jsonl"

    code = main(["--snapshot", str(CORPUS), "--sortie", str(sortie)])

    assert code == 0
    assert len(lire_jsonl(sortie)) == 12
    assert "12 offre(s) écrite(s)" in capsys.readouterr().out


def test_cli_snapshot_absent(tmp_path):
    code = main(["--snapshot", "donnees/absent.jsonl", "--sortie", str(tmp_path / "x.jsonl")])

    assert code == 1
