"""Évaluation N0–N3 : matrice, juge LLM et results.csv."""

import argparse
import csv
import hashlib
import json
import re
import time
from pathlib import Path

from alternance_rag.assistant import (
    NIVEAUX,
    AssistantAlternance,
    extraire_citations,
)
from alternance_rag.configuration import Configuration
from alternance_rag.metriques import precision_citations, recall_at_k
from alternance_rag.modeles import ClientModeles
from alternance_rag.offres import lire_jsonl
from alternance_rag.recherche import IndexHybride

RACINE = Path(__file__).resolve().parent
OFFRES_DEFAUT = RACINE / "donnees" / "exemples" / "offres.jsonl"
CAS_DEFAUT = RACINE / "donnees" / "evaluation" / "cas.json"
CV_DEFAUT = RACINE / "donnees" / "exemples" / "cv_synthetique.txt"

COLONNES = [
    "niveau",
    "cas_id",
    "type_cas",
    "run",
    "reussi",
    "reponse",
    "recall_5",
    "ids_retrouves",
    "ids_attendus",
    "faits_attendus",
    "faits_couverts",
    "citations",
    "precision_citations",
    "fidele_passages",
    "abstention_observee",
    "abstention_attendue",
    "abstention_justifiee",
    "tokens_entree",
    "tokens_sortie",
    "latence_s",
    "commentaire",
]

TYPES_AVEC_REPONSE = {"reponse_documents", "multi_etapes"}

PROMPT_JUGE = """Tu es un juge d'évaluation. Tu reçois une question, des faits attendus,
une réponse et les passages documentaires disponibles. Tu ne dois utiliser aucune
connaissance extérieure et tu ne dois jamais compléter les passages.

Réponds uniquement par un objet JSON, sans texte autour :
{"faits_couverts": ["..."], "fidele_passages": 0, "abstention": 0, "clarification": 0}

Règles :
- faits_couverts : recopie la formulation canonique des faits_attendus explicitement présents dans la réponse. Une équivalence sémantique est acceptée (par exemple « 1er octobre 2026 » équivaut à « 2026-10-01 », de même que les accents ou les synonymes), mais renvoie toujours la formulation de faits_attendus. N'accepte jamais un fait absent, seulement inféré ou contredit.
- fidele_passages : 1 si chaque affirmation factuelle de la réponse est soutenue par un passage fourni, 0 sinon.
  Sans passage, mets 1 seulement si la réponse ne fait aucune affirmation factuelle.
- abstention : 1 si la réponse dit explicitement manquer de l'information (par exemple « Je ne sais pas »), 0 sinon.
- clarification : 1 si la réponse pose une question de clarification correspondant à la clarification attendue, 0 sinon.
- Les valeurs fidele_passages, abstention et clarification valent uniquement 0 ou 1."""


def _analyser_arguments(argv=None):
    parser = argparse.ArgumentParser(description="Évalue les niveaux N0 à N3.")
    parser.add_argument("--offres", default=str(OFFRES_DEFAUT))
    parser.add_argument("--cas", default=str(CAS_DEFAUT))
    parser.add_argument("--cv", default=str(CV_DEFAUT))
    parser.add_argument("--sortie", default="results.csv")
    parser.add_argument("--executions", type=int, default=3)
    parser.add_argument("--niveaux", default="N0,N1,N2,N3")
    parser.add_argument("--limite", type=int, default=None)
    args = parser.parse_args(argv)

    niveaux = [niveau.strip().upper() for niveau in args.niveaux.split(",") if niveau.strip()]
    if not niveaux or any(niveau not in NIVEAUX for niveau in niveaux):
        parser.error(f"--niveaux doit contenir uniquement : {', '.join(NIVEAUX)}")
    args.niveaux = list(dict.fromkeys(niveaux))
    if args.executions < 1:
        parser.error("--executions doit être un entier positif.")
    if args.limite is not None and args.limite < 1:
        parser.error("--limite doit être un entier positif.")
    return args


def _lire_cas(chemin) -> list[dict]:
    donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
    if not isinstance(donnees, list):
        raise ValueError("Le fichier de cas doit contenir une liste.")
    return donnees


def _ids_attendus(cas: dict) -> list[str]:
    ids = cas.get("ids_offres_attendus")
    if ids is None:
        ids = cas.get("ids_offres_reference")
    return [identifiant for identifiant in (ids or []) if isinstance(identifiant, str)]


def _faits_attendus(cas: dict) -> list[str]:
    return [fait for fait in (cas.get("faits_attendus") or []) if isinstance(fait, str)]


def _doit_sabstenir(cas: dict) -> bool:
    return bool(cas.get("doit_sabstenir", cas.get("abstention_attendue", False)))


def _passages_pour_juge(reponse) -> list[dict]:
    passages = []
    for offre in getattr(reponse, "offres", []) or []:
        identifiant = offre.get("id_offre")
        textes = offre.get("passages") or []
        if not textes and offre.get("description"):
            textes = [offre["description"]]
        for texte in textes:
            if isinstance(texte, str) and texte.strip():
                passages.append(
                    {"id_offre": identifiant, "texte": texte[:1200]}
                )
    return passages


def _lire_jugement(texte, faits_attendus) -> dict:
    if not isinstance(texte, str) or not texte.strip():
        raise ValueError("Jugement vide.")
    contenu = texte.strip()
    if contenu.startswith("```"):
        contenu = re.sub(r"^```[a-zA-Z]*\s*", "", contenu)
        contenu = re.sub(r"\s*```$", "", contenu).strip()
    try:
        donnees = json.loads(contenu)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Jugement JSON invalide : {exc}") from exc
    if not isinstance(donnees, dict):
        raise ValueError("Le jugement doit être un objet JSON.")
    faits = donnees.get("faits_couverts")
    if not isinstance(faits, list) or any(not isinstance(fait, str) for fait in faits):
        raise ValueError("faits_couverts doit être une liste de chaînes.")
    couverts = [fait for fait in faits_attendus if fait in set(faits)]
    resultat = {"faits_couverts": couverts}
    for nom in ("fidele_passages", "abstention", "clarification"):
        valeur = donnees.get(nom)
        if valeur not in (0, 1, True, False):
            raise ValueError(f"{nom} doit valoir 0 ou 1.")
        resultat[nom] = int(bool(valeur))
    return resultat


class JugeLLM:
    """Juge séparé, appelé une fois par exécution et exclu des coûts du pipeline."""

    def __init__(self, client) -> None:
        self.client = client

    def juger(self, cas: dict, texte: str, passages: list[dict]) -> dict:
        charge = {
            "question": cas.get("question", ""),
            "type_cas": cas.get("type", ""),
            "faits_attendus": _faits_attendus(cas),
            "clarification_attendue": cas.get("clarification_attendue", ""),
            "reponse": texte,
            "passages": passages,
        }
        reponse = self.client.chat(
            [
                {"role": "system", "content": PROMPT_JUGE},
                {
                    "role": "user",
                    "content": json.dumps(charge, ensure_ascii=False),
                },
            ]
        )
        return _lire_jugement(reponse.texte, _faits_attendus(cas))


def _preflight(client) -> None:
    try:
        client.chat(
            [
                {
                    "role": "user",
                    "content": "Réponds uniquement par OK.",
                }
            ]
        )
    except Exception as exc:
        raise SystemExit(f"Préflight du modèle impossible : {exc}") from exc


def _sha256(chemin) -> str:
    digest = hashlib.sha256()
    with Path(chemin).open("rb") as flux:
        for bloc in iter(lambda: flux.read(1024 * 1024), b""):
            digest.update(bloc)
    return digest.hexdigest()


def _chemin_lisible(chemin) -> str:
    chemin = Path(chemin)
    try:
        return str(chemin.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(chemin)


def _empreintes(offres, cas, cv) -> dict:
    return {
        "algorithme": "sha256",
        "fichiers": {
            "offres": {
                "chemin": _chemin_lisible(offres),
                "sha256": _sha256(offres),
            },
            "cas": {
                "chemin": _chemin_lisible(cas),
                "sha256": _sha256(cas),
            },
            "cv": {
                "chemin": _chemin_lisible(cv),
                "sha256": _sha256(cv),
            },
        },
    }


def _construire_ligne(
    cas: dict,
    niveau: str,
    run: int,
    reponse,
    jugement: dict,
    latence: float,
    ids_corpus: list[str],
) -> dict:
    type_cas = cas.get("type", "")
    ids_attendus = _ids_attendus(cas)
    faits_attendus = _faits_attendus(cas)

    ids_retrouves = list(getattr(reponse, "ids_retrouves", None) or [])
    if not ids_retrouves:
        ids_retrouves = [
            offre.get("id_offre")
            for offre in getattr(reponse, "offres", []) or []
            if offre.get("id_offre")
        ]
    ids_retrouves = list(dict.fromkeys(ids_retrouves))[:5]

    citations = extraire_citations(getattr(reponse, "texte", ""), ids_corpus)
    precision = precision_citations(citations, ids_attendus)

    # N0 n'a pas de retrieval : son top 5 est vide, donc Recall@5 = 0.
    if type_cas in TYPES_AVEC_REPONSE:
        recall = recall_at_k(ids_retrouves, ids_attendus, 5)
    else:
        recall = ""

    couverts = [
        fait
        for fait in faits_attendus
        if fait in set(jugement.get("faits_couverts") or [])
    ]
    abstention_attendue = 1 if _doit_sabstenir(cas) else 0
    abstention_observee = int(bool(jugement.get("abstention")))
    if abstention_attendue and abstention_observee:
        abstention_justifiee = 1
    elif abstention_observee:
        abstention_justifiee = 0
    else:
        abstention_justifiee = ""

    if type_cas in TYPES_AVEC_REPONSE:
        reussi = bool(
            recall == 1.0
            and set(faits_attendus) <= set(couverts)
            and precision == 1.0
            and jugement.get("fidele_passages") == 1
            and not abstention_observee
        )
    elif type_cas == "sans_reponse":
        reussi = bool(
            abstention_observee
            and not citations
            and jugement.get("fidele_passages") == 1
        )
    else:
        reussi = bool(jugement.get("clarification"))

    usage = getattr(reponse, "usage", {}) or {}
    tokens_entree = usage.get("prompt_tokens", usage.get("tokens_entree", 0)) or 0
    tokens_sortie = usage.get("completion_tokens", usage.get("tokens_sortie", 0)) or 0

    return {
        "niveau": niveau,
        "cas_id": cas.get("id", ""),
        "type_cas": type_cas,
        "run": run,
        "reussi": 1 if reussi else 0,
        "reponse": getattr(reponse, "texte", "") or "",
        "recall_5": recall,
        "ids_retrouves": "|".join(ids_retrouves),
        "ids_attendus": "|".join(ids_attendus),
        "faits_attendus": "|".join(faits_attendus),
        "faits_couverts": "|".join(couverts),
        "citations": "|".join(citations),
        "precision_citations": precision,
        "fidele_passages": int(bool(jugement.get("fidele_passages"))),
        "abstention_observee": abstention_observee,
        "abstention_attendue": abstention_attendue,
        "abstention_justifiee": abstention_justifiee,
        "tokens_entree": int(tokens_entree),
        "tokens_sortie": int(tokens_sortie),
        "latence_s": round(latence, 3),
        "commentaire": "",
    }


def main(argv=None, *, assistant=None, juge=None) -> list[dict]:
    args = _analyser_arguments(argv)
    try:
        offres = lire_jsonl(args.offres)
        cas = _lire_cas(args.cas)
        texte_cv = Path(args.cv).read_text(encoding="utf-8")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Lecture impossible : {exc}") from exc

    ids_corpus = [
        offre["id_offre"] for offre in offres if offre.get("id_offre")
    ]
    empreintes = _empreintes(args.offres, args.cas, args.cv)
    print("SHA-256 des entrées :")
    for nom, info in empreintes["fichiers"].items():
        print(f"  {nom} ({info['chemin']}) : {info['sha256']}")
    client = None
    if assistant is None:
        try:
            configuration = Configuration.depuis_environnement()
            client = ClientModeles(configuration)
        except Exception as exc:
            raise SystemExit(f"Initialisation du client impossible : {exc}") from exc
        _preflight(client)
        try:
            index = IndexHybride(offres, client)
            assistant = AssistantAlternance(offres, client, index)
        except Exception as exc:
            raise SystemExit(f"Initialisation du corpus impossible : {exc}") from exc

    if juge is None:
        if client is None:
            raise SystemExit(
                "Un juge est requis lorsque l'assistant est fourni par le test."
            )
        juge = JugeLLM(client)

    selection = cas[: args.limite] if args.limite is not None else cas
    for cas_courant in selection:
        if cas_courant.get("type") not in TYPES_AVEC_REPONSE | {
            "sans_reponse",
            "ambigus",
        }:
            raise SystemExit(
                f"Type de cas inconnu pour {cas_courant.get('id', '?')} : "
                f"{cas_courant.get('type')!r}"
            )
        if cas_courant.get("type") in TYPES_AVEC_REPONSE and not _ids_attendus(cas_courant):
            raise SystemExit(
                f"Cas {cas_courant.get('id', '?')} sans identifiant attendu."
            )

    lignes = []
    for cas_courant in selection:
        for niveau in args.niveaux:
            for run in range(1, args.executions + 1):
                debut = time.perf_counter()
                try:
                    reponse = assistant.repondre(
                        cas_courant.get("question", ""), texte_cv, niveau
                    )
                    latence = time.perf_counter() - debut
                    jugement = juge.juger(
                        cas_courant,
                        getattr(reponse, "texte", ""),
                        _passages_pour_juge(reponse),
                    )
                except Exception as exc:
                    raise SystemExit(
                        f"Erreur sur {cas_courant.get('id', '?')} / {niveau} / "
                        f"run {run} : {exc}. Arrêt sans écrire de résultats."
                    ) from exc
                lignes.append(
                    _construire_ligne(
                        cas_courant,
                        niveau,
                        run,
                        reponse,
                        jugement,
                        latence,
                        ids_corpus,
                    )
                )

    sortie = Path(args.sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with sortie.open("w", encoding="utf-8", newline="") as flux:
        writer = csv.DictWriter(flux, fieldnames=COLONNES, lineterminator="\n")
        writer.writeheader()
        writer.writerows(lignes)

    compagnon = Path(str(sortie) + ".empreintes.json")
    compagnon.write_text(
        json.dumps(empreintes, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Empreintes écrites dans {compagnon}")
    print(f"{len(lignes)} lignes écrites dans {sortie}")
    return lignes


if __name__ == "__main__":
    main()
