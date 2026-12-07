import app
from alternance_rag.assistant import ReponseAssistant


OFFRE = {
    "id_offre": "corpus:A",
    "titre": "Data Analyst",
    "entreprise": "Alpha",
    "lieu": "Nanterre",
    "departement": "92",
    "url": "https://exemple.test/a",
    "source": "test",
    "type_contrat": ["Apprentissage"],
    "diplome_requis": "Master",
    "mode_travail": "présentiel",
    "duree_mois": 12,
}


def test_formater_ajoute_sources_et_outils():
    reponse = ReponseAssistant(
        texte="Je recommande [corpus:A].",
        niveau="N2",
        offres=[OFFRE],
        outils_utilises=["rechercher_offres"],
        citations=["corpus:A"],
    )

    markdown = app._formater(reponse)

    assert markdown.startswith("Je recommande [corpus:A].")
    assert "## Sources" in markdown
    assert "`corpus:A`" in markdown
    assert "Data Analyst" in markdown
    assert "Alpha" in markdown
    assert "https://exemple.test/a" in markdown
    assert "## Outils utilisés" in markdown
    assert "rechercher_offres" in markdown


def test_formater_sans_source_ni_outil():
    reponse = ReponseAssistant(texte="Je ne sais pas.", niveau="N0")

    markdown = app._formater(reponse)

    assert markdown.startswith("Je ne sais pas.")
    assert "## Sources" in markdown
    assert "Aucune source." in markdown
    assert "## Outils utilisés" not in markdown


def test_repondre_utilise_le_cv_synthetique_par_defaut(monkeypatch):
    appels = []

    class FauxAssistant:
        def repondre(self, question, texte_cv, niveau):
            appels.append((question, texte_cv, niveau))
            return ReponseAssistant(texte="OK", niveau=niveau)

    monkeypatch.setattr(app, "_assistant", FauxAssistant())

    resultat = app.repondre("Question", [], None, "N1")

    assert resultat.startswith("OK")
    assert "## Sources" in resultat
    assert appels[0][0] == "Question"
    assert "Camille" in appels[0][1]
    assert appels[0][2] == "N1"


def test_repondre_refuse_une_question_vide(monkeypatch):
    monkeypatch.setattr(app, "_assistant", object())

    assert "question" in app.repondre("   ", [], None, "N1").lower()


def test_repondre_masque_les_details_techniques(monkeypatch):
    class AssistantEnPanne:
        def repondre(self, *args, **kwargs):
            raise RuntimeError("Authorization: Bearer sk-fausse-cle-123 ; panne réseau")

    monkeypatch.setattr(app, "_assistant", AssistantEnPanne())

    resultat = app.repondre("Question", [], None, "N1")

    assert resultat == (
        "Impossible de traiter la demande. Vérifiez le PDF et la configuration "
        "des API, puis réessayez."
    )
    assert "sk-fausse-cle-123" not in resultat
    assert "panne réseau" not in resultat
    assert "Traceback" not in resultat


def test_chemin_offres_respecte_la_configuration(monkeypatch, tmp_path):
    monkeypatch.delenv("OFFRES_JSONL", raising=False)
    attendu = app.OFFRES_REELLES if app.OFFRES_REELLES.exists() else app.OFFRES_SYNTHETIQUES
    assert app._chemin_offres() == attendu

    chemin = tmp_path / "offres.jsonl"
    chemin.write_text("", encoding="utf-8")
    monkeypatch.setenv("OFFRES_JSONL", str(chemin))
    assert app._chemin_offres() == chemin


def test_creer_interface_sans_serveur():
    interface = app.creer_interface()

    assert interface.analytics_enabled is False
    assert interface.api_visibility == "private"
    assert len(interface.additional_inputs) == 2


def test_charger_cv_absent_utilise_le_cv_synthetique():
    texte = app._charger_cv(None)
    assert texte == app.CV_SYNTHETIQUE.read_text(encoding="utf-8")
