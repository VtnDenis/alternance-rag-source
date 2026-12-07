"""Métriques pures pour comparer les stratégies d'évaluation N0 à N3."""

import math
from typing import Iterable, Sequence

TYPES_CAS = {"reponse_documents", "multi_etapes", "sans_reponse", "ambigus"}
TYPES_AVEC_REPONSE = {"reponse_documents", "multi_etapes"}
CHAMPS_MANQUANTS = (
    "run",
    "reussi",
    "recall_5",
    "exactitude",
    "precision_citations",
    "fidelite",
    "abstention",
    "tokens_entree",
    "tokens_sortie",
    "latence_s",
)


def recall_at_k(recuperes: Sequence[str], attendus: Sequence[str], k: int) -> float:
    """Part des identifiants attendus présents dans les k premiers résultats.

    Le recall n'est pas défini pour un cas sans identifiant attendu : une
    ValueError est levée pour que les cas sans réponse soient exclus du calcul.
    """
    if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
        raise ValueError("k doit être un entier strictement positif.")
    attendus_uniques = set(attendus)
    if not attendus_uniques:
        raise ValueError("Recall non défini sans identifiant attendu.")
    return len(attendus_uniques & set(recuperes[:k])) / len(attendus_uniques)


def pass_3(succes: Sequence[bool]) -> bool:
    """Indique si les trois exécutions d'un même cas ont toutes réussi."""
    if len(succes) != 3:
        raise ValueError("pass^3 attend exactement trois exécutions.")
    return all(succes)


def taux_abstention(
    abstentions_attendues: Sequence[bool],
    abstentions_observees: Sequence[bool],
) -> dict[str, float | int]:
    """Taux d'abstention, avec abstentions justifiées et injustifiées.

    ``taux_abstention_correcte`` rapporte les abstentions justifiées aux cas
    qui exigeaient une abstention ; ``taux_abstention_a_tort`` rapporte les
    abstentions injustifiées aux cas qui attendaient une réponse.
    """
    if len(abstentions_attendues) != len(abstentions_observees):
        raise ValueError("Les deux listes doivent avoir la même longueur.")

    total = len(abstentions_attendues)
    if total == 0:
        return {
            "total": 0,
            "abstentions": 0,
            "a_raison": 0,
            "a_tort": 0,
            "taux_abstention": 0.0,
            "taux_abstention_correcte": 0.0,
            "taux_abstention_a_tort": 0.0,
        }

    attendues = sum(1 for attendue in abstentions_attendues if attendue)
    abstentions = sum(1 for observee in abstentions_observees if observee)
    a_raison = sum(
        1
        for attendue, observee in zip(abstentions_attendues, abstentions_observees)
        if attendue and observee
    )
    a_tort = sum(
        1
        for attendue, observee in zip(abstentions_attendues, abstentions_observees)
        if observee and not attendue
    )
    return {
        "total": total,
        "abstentions": abstentions,
        "a_raison": a_raison,
        "a_tort": a_tort,
        "taux_abstention": abstentions / total,
        "taux_abstention_correcte": a_raison / attendues if attendues else 0.0,
        "taux_abstention_a_tort": a_tort / (total - attendues)
        if total > attendues
        else 0.0,
    }


def precision_citations(
    citations: Sequence[str],
    attendus: Sequence[str],
    acceptes: Sequence[str] = (),
) -> float:
    """Part des citations qui correspondent à un identifiant attendu ou accepté.

    Une réponse sans citation a une précision de 0.0. Les doublons de citation
    sont comptés une seule fois.
    """
    citations_uniques = list(dict.fromkeys(citations))
    if not citations_uniques:
        return 0.0
    valides = set(attendus) | set(acceptes)
    return sum(1 for citation in citations_uniques if citation in valides) / len(
        citations_uniques
    )


def _texte(valeur: object) -> str:
    return "" if valeur is None else str(valeur).strip()


def _nombre(valeur: object, champ: str) -> float | None:
    texte = _texte(valeur)
    if not texte:
        return None
    try:
        nombre = float(texte.replace(",", "."))
    except ValueError as exc:
        raise ValueError(
            f"Valeur numérique invalide pour {champ} : {texte!r}."
        ) from exc
    if not math.isfinite(nombre):
        raise ValueError(f"Valeur numérique non finie pour {champ} : {texte!r}.")
    return nombre


def _proportion(valeur: object, champ: str) -> float | None:
    nombre = _nombre(valeur, champ)
    if nombre is not None and not 0.0 <= nombre <= 1.0:
        raise ValueError(f"Valeur hors de [0, 1] pour {champ} : {nombre}.")
    return nombre


def _entier(valeur: object, champ: str) -> int | None:
    nombre = _nombre(valeur, champ)
    if nombre is None:
        return None
    if not nombre.is_integer() or nombre < 0:
        raise ValueError(
            f"Valeur entière positive attendue pour {champ} : {_texte(valeur)!r}."
        )
    return int(nombre)


def _reel_non_negatif(valeur: object, champ: str) -> float | None:
    nombre = _nombre(valeur, champ)
    if nombre is not None and nombre < 0:
        raise ValueError(f"Valeur positive attendue pour {champ} : {nombre}.")
    return nombre


def _booleen(valeur: object, champ: str) -> bool | None:
    texte = _texte(valeur).lower()
    if not texte:
        return None
    if texte in {"1", "1.0", "true", "vrai", "oui", "o"}:
        return True
    if texte in {"0", "0.0", "false", "faux", "non", "n"}:
        return False
    raise ValueError(f"Valeur booléenne invalide pour {champ} : {texte!r}.")


def _liste(valeur: object) -> list[str]:
    return [
        element.strip()
        for element in _texte(valeur).split("|")
        if element.strip()
    ]


def _exactitude(ligne: dict) -> float | None:
    attendus = set(_liste(ligne.get("faits_attendus")))
    if not attendus:
        return None
    couverts = set(_liste(ligne.get("faits_couverts")))
    return len(attendus & couverts) / len(attendus)


def _evaluer_pass_3(lignes: Sequence[dict]) -> tuple[bool, bool | None]:
    """Retourne (cas complet, pass^3) ; pass^3 vaut None si non évaluable."""
    runs = [_texte(ligne.get("run")) for ligne in lignes]
    complet = (
        len(lignes) == 3
        and all(run for run in runs)
        and len(set(runs)) == 3
    )
    if not complet:
        return False, None
    succes = [_booleen(ligne.get("reussi"), "reussi") for ligne in lignes]
    if any(valeur is None for valeur in succes):
        return True, None
    return True, all(succes)


def _moyenne(valeurs: Sequence[float | int]) -> float | None:
    return sum(valeurs) / len(valeurs) if valeurs else None


def agreger_par_niveau(resultats: Iterable[dict]) -> dict[str, dict]:
    """Agrège des lignes de ``results.csv`` par niveau.

    Les valeurs peuvent être des chaînes issues de ``csv.DictReader`` ou des
    types Python natifs. Les champs manquants sont ignorés dans les moyennes et
    comptés dans ``valeurs_manquantes`` ; une valeur mal formée lève une
    ValueError explicite.

    ``pass^3`` n'est évalué que pour les cas ayant exactement trois lignes avec
    trois valeurs de ``run`` distinctes et trois ``reussi`` renseignés. Les
    autres cas sont comptés dans ``cas_incomplets`` ou
    ``cas_pass_3_non_evalues``.
    """
    groupes: dict[str, list[dict]] = {}
    for ligne in resultats:
        niveau = _texte(ligne.get("niveau"))
        cas_id = _texte(ligne.get("cas_id"))
        type_cas = _texte(ligne.get("type_cas"))
        if not niveau:
            raise ValueError("Ligne sans niveau exploitable.")
        if not cas_id:
            raise ValueError(f"Ligne sans cas_id exploitable pour le niveau {niveau}.")
        if type_cas not in TYPES_CAS:
            raise ValueError(
                f"Type de cas invalide pour {cas_id} (niveau {niveau}) : "
                f"{type_cas!r}."
            )
        groupes.setdefault(niveau, []).append(ligne)

    agregats = {}
    for niveau, groupe in groupes.items():
        manquants = {champ: 0 for champ in CHAMPS_MANQUANTS}
        recalls: list[float] = []
        exactitudes: list[float] = []
        precisions: list[float] = []
        fidelites: list[bool] = []
        tokens_entree: list[int] = []
        tokens_sortie: list[int] = []
        latences: list[float] = []
        executions_reussies = 0
        executions_reussies_evaluees = 0
        abstentions_observees = 0
        abstentions_attendues = 0
        abstentions_a_raison = 0
        abstentions_a_tort = 0
        executions_abstention_evaluees = 0

        lignes_par_cas: dict[str, list[dict]] = {}
        for ligne in groupe:
            type_cas = _texte(ligne["type_cas"])
            est_reponse = type_cas in TYPES_AVEC_REPONSE
            lignes_par_cas.setdefault(_texte(ligne["cas_id"]), []).append(ligne)

            if not _texte(ligne.get("run")):
                manquants["run"] += 1

            reussi = _booleen(ligne.get("reussi"), "reussi")
            if reussi is None:
                manquants["reussi"] += 1
            else:
                executions_reussies_evaluees += 1
                if reussi:
                    executions_reussies += 1

            if est_reponse:
                recall = _proportion(ligne.get("recall_5"), "recall_5")
                if recall is None:
                    manquants["recall_5"] += 1
                else:
                    recalls.append(recall)

                exactitude = _exactitude(ligne)
                if exactitude is None:
                    manquants["exactitude"] += 1
                else:
                    exactitudes.append(exactitude)

                precision = _proportion(
                    ligne.get("precision_citations"), "precision_citations"
                )
                if precision is None:
                    manquants["precision_citations"] += 1
                else:
                    precisions.append(precision)

                fidelite = _booleen(ligne.get("fidele_passages"), "fidele_passages")
                if fidelite is None:
                    manquants["fidelite"] += 1
                else:
                    fidelites.append(fidelite)

            attendue = _booleen(
                ligne.get("abstention_attendue"), "abstention_attendue"
            )
            observee = _booleen(
                ligne.get("abstention_observee"), "abstention_observee"
            )
            if attendue is None or observee is None:
                manquants["abstention"] += 1
            else:
                executions_abstention_evaluees += 1
                if attendue:
                    abstentions_attendues += 1
                if observee:
                    abstentions_observees += 1
                if attendue and observee:
                    abstentions_a_raison += 1
                if observee and not attendue:
                    abstentions_a_tort += 1

            token_entree = _entier(ligne.get("tokens_entree"), "tokens_entree")
            if token_entree is None:
                manquants["tokens_entree"] += 1
            else:
                tokens_entree.append(token_entree)

            token_sortie = _entier(ligne.get("tokens_sortie"), "tokens_sortie")
            if token_sortie is None:
                manquants["tokens_sortie"] += 1
            else:
                tokens_sortie.append(token_sortie)

            latence = _reel_non_negatif(ligne.get("latence_s"), "latence_s")
            if latence is None:
                manquants["latence_s"] += 1
            else:
                latences.append(latence)

        cas_complets = 0
        cas_pass_3 = 0
        cas_pass_3_evalues = 0
        for lignes_cas in lignes_par_cas.values():
            complet, resultat = _evaluer_pass_3(lignes_cas)
            if not complet:
                continue
            cas_complets += 1
            if resultat is None:
                continue
            cas_pass_3_evalues += 1
            if resultat:
                cas_pass_3 += 1

        cas = len(lignes_par_cas)
        executions = len(groupe)
        agregats[niveau] = {
            "executions": executions,
            "cas": cas,
            "cas_complets": cas_complets,
            "cas_incomplets": cas - cas_complets,
            "executions_reussies": executions_reussies,
            "taux_reussite_executions": executions_reussies
            / executions_reussies_evaluees
            if executions_reussies_evaluees
            else None,
            "cas_pass_3": cas_pass_3,
            "cas_pass_3_evalues": cas_pass_3_evalues,
            "cas_pass_3_non_evalues": cas_complets - cas_pass_3_evalues,
            "taux_pass_3": cas_pass_3 / cas_pass_3_evalues
            if cas_pass_3_evalues
            else None,
            "recall_5_moyen": _moyenne(recalls),
            "exactitude_moyenne": _moyenne(exactitudes),
            "precision_citations_moyenne": _moyenne(precisions),
            "fidelite_moyenne": _moyenne(fidelites),
            "abstentions_observees": abstentions_observees,
            "abstentions_attendues": abstentions_attendues,
            "abstentions_a_raison": abstentions_a_raison,
            "abstentions_a_tort": abstentions_a_tort,
            "taux_abstention": abstentions_observees
            / executions_abstention_evaluees
            if executions_abstention_evaluees
            else None,
            "taux_abstention_correcte": abstentions_a_raison / abstentions_attendues
            if abstentions_attendues
            else None,
            "taux_abstention_a_tort": abstentions_a_tort
            / (executions_abstention_evaluees - abstentions_attendues)
            if executions_abstention_evaluees > abstentions_attendues
            else None,
            "tokens_entree_moyens": _moyenne(tokens_entree),
            "tokens_sortie_moyens": _moyenne(tokens_sortie),
            "latence_moyenne_s": _moyenne(latences),
            "executions_avec_valeur": {
                "reussi": executions_reussies_evaluees,
                "recall_5": len(recalls),
                "exactitude": len(exactitudes),
                "precision_citations": len(precisions),
                "fidelite": len(fidelites),
                "abstention": executions_abstention_evaluees,
                "tokens_entree": len(tokens_entree),
                "tokens_sortie": len(tokens_sortie),
                "latence_s": len(latences),
            },
            "valeurs_manquantes": manquants,
        }
    return agregats
