"""Interface Gradio minimale pour interroger les quatre niveaux du MVP."""

import os
from pathlib import Path

import gradio as gr

from alternance_rag.assistant import NIVEAUX, AssistantAlternance
from alternance_rag.configuration import Configuration
from alternance_rag.cv import extraire_texte_cv
from alternance_rag.modeles import ClientModeles
from alternance_rag.offres import lire_jsonl
from alternance_rag.recherche import IndexHybride

RACINE = Path(__file__).resolve().parent
OFFRES_SYNTHETIQUES = RACINE / "donnees" / "exemples" / "offres.jsonl"
OFFRES_REELLES = RACINE / "donnees" / "exemples" / "offres_reelles.jsonl"
CV_SYNTHETIQUE = RACINE / "donnees" / "exemples" / "cv_synthetique.txt"

_assistant = None


def _chemin_offres() -> Path:
    """OFFRES_JSONL prioritaire, puis le snapshot réel, puis le synthétique."""
    configure = os.getenv("OFFRES_JSONL", "").strip()
    if configure:
        return Path(configure)
    return OFFRES_REELLES if OFFRES_REELLES.is_file() else OFFRES_SYNTHETIQUES


def _charger_assistant():
    """Construit corpus, index et client une seule fois, au premier appel."""
    global _assistant
    if _assistant is None:
        configuration = Configuration.depuis_environnement()
        client = ClientModeles(configuration)
        offres = lire_jsonl(_chemin_offres())
        index = IndexHybride(offres, client)
        _assistant = AssistantAlternance(offres, client, index)
    return _assistant


def _charger_cv(fichier) -> str:
    if fichier:
        return extraire_texte_cv(fichier)
    return CV_SYNTHETIQUE.read_text(encoding="utf-8")


def _formater(reponse) -> str:
    morceaux = [reponse.texte.strip()]
    lignes = []
    vus = set()
    for offre in reponse.offres:
        identifiant = offre.get("id_offre")
        if not identifiant or identifiant in vus:
            continue
        vus.add(identifiant)
        titre = offre.get("titre") or "Sans titre"
        entreprise = offre.get("entreprise") or ""
        url = offre.get("url") or ""
        ligne = f"- `{identifiant}` — {titre}"
        if entreprise:
            ligne += f", {entreprise}"
        if url:
            ligne += f" — {url}"
        lignes.append(ligne)
    morceaux.append("## Sources\n\n" + ("\n".join(lignes) if lignes else "Aucune source."))
    if reponse.niveau == "N2":
        outils = "\n".join(f"- `{nom}`" for nom in reponse.outils_utilises)
        morceaux.append("## Outils utilisés\n\n" + (outils or "Aucun outil."))
    return "\n\n".join(morceaux)


def repondre(message, historique, fichier_cv, niveau):
    """Callback Gradio : réponse Markdown, sans exposer secret ni traceback."""
    if not isinstance(message, str) or not message.strip():
        return "Posez une question sur les offres ou sur votre CV."
    if niveau not in NIVEAUX:
        return "Niveau inconnu : choisissez N0, N1, N2 ou N3."
    try:
        texte_cv = _charger_cv(fichier_cv)
        reponse = _charger_assistant().repondre(
            message.strip(), texte_cv, niveau
        )
        return _formater(reponse)
    except Exception:
        return (
            "Impossible de traiter la demande. Vérifiez le PDF et la configuration "
            "des API, puis réessayez."
        )


def creer_interface():
    return gr.ChatInterface(
        repondre,
        additional_inputs=[
            gr.File(type="filepath", label="CV PDF"),
            gr.Radio(
                choices=list(NIVEAUX), value="N1", label="Niveau"
            ),
        ],
        title="Alternance RAG",
        description=(
            "Posez une question sur les offres d'alternance. Sans PDF, le CV "
            "synthétique de démonstration est utilisé."
        ),
        analytics_enabled=False,
        # Gradio 6 remplace show_api=False par api_visibility="private".
        api_visibility="private",
    )


if __name__ == "__main__":
    creer_interface().launch(share=False)
