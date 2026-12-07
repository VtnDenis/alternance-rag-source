"""Index de recherche hybride : BM25 et embeddings Chroma fusionnés en RRF."""

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable, Sequence

import chromadb
from rank_bm25 import BM25Okapi

CHEMIN_CACHE_DEFAUT = (
    Path(__file__).resolve().parents[1] / "donnees" / "cache" / "chroma"
)
TAILLE_PASSAGE = 1000
CHEVAUCHEMENT = 120
TAILLE_LOT_EMBEDDINGS = 64
K_RRF = 60
K_CANDIDATS = 20
TOP_DEFAUT = 5

_MOT = re.compile(r"[0-9a-zàâäçéèêëîïôöùûüÿœæ]+")


def tokeniser(texte: str) -> list[str]:
    """Découpe un texte en mots minuscules, accents conservés, sans dépendance."""
    return _MOT.findall(texte.lower())


def _morceaux(texte: str, taille: int, chevauchement: int) -> list[str]:
    """Découpe aux espaces en gardant des mots entiers et un léger recouvrement."""
    mots = texte.split()
    morceaux = []
    debut = 0
    while debut < len(mots):
        fin = debut
        longueur = 0
        while fin < len(mots) and (
            longueur == 0 or longueur + 1 + len(mots[fin]) <= taille
        ):
            longueur += len(mots[fin]) + (1 if longueur else 0)
            fin += 1
        morceaux.append(" ".join(mots[debut:fin]))
        if fin >= len(mots):
            break
        retour = fin
        longueur_retour = 0
        while retour > debut + 1 and longueur_retour < chevauchement:
            retour -= 1
            longueur_retour += len(mots[retour]) + 1
        debut = retour
    return morceaux


def _texte(valeur: Any) -> str:
    return valeur.strip() if isinstance(valeur, str) else ""


def _liste_textes(valeur: Any) -> str:
    if isinstance(valeur, str):
        return valeur.strip()
    if isinstance(valeur, (list, tuple)):
        textes = [_texte(element) for element in valeur]
        return ", ".join(texte for texte in textes if texte)
    return ""


def _duree_mois(valeur: Any) -> str:
    if isinstance(valeur, bool) or valeur is None:
        return ""
    if isinstance(valeur, (int, float)):
        return f"{valeur:g} mois"
    valeur = _texte(valeur)
    return f"{valeur} mois" if valeur else ""


def decouper_offre(
    offre: dict,
    *,
    taille: int = TAILLE_PASSAGE,
    chevauchement: int = CHEVAUCHEMENT,
) -> list[dict]:
    """Découpe une offre en passages stables, contextualisés par son en-tête."""
    id_offre = _texte(offre.get("id_offre"))
    if not id_offre:
        raise ValueError("Offre sans id_offre : impossible de créer des passages.")
    entete = " — ".join(
        filtre
        for filtre in (
            _texte(offre.get("titre")),
            _texte(offre.get("entreprise")),
            _texte(offre.get("lieu")),
        )
        if filtre
    )
    diplome = _texte(offre.get("diplome_requis")) or _texte(
        offre.get("niveau_diplome")
    )
    europeen = _texte(offre.get("niveau_diplome_europeen"))
    if europeen:
        diplome = (
            f"{diplome} (niveau {europeen})" if diplome else f"niveau {europeen}"
        )
    faits = (
        ("Contrat", _liste_textes(offre.get("type_contrat"))),
        ("Diplôme", diplome),
        ("Mode", _texte(offre.get("mode_travail"))),
        ("Durée", _duree_mois(offre.get("duree_mois"))),
        ("Département", _texte(offre.get("departement"))),
        ("Publication", _texte(offre.get("date_publication"))),
        ("Début", _texte(offre.get("date_debut"))),
        ("ROME", _liste_textes(offre.get("romes"))),
    )
    contexte = " | ".join(
        f"{nom} : {valeur}" for nom, valeur in faits if valeur
    )
    prefixe = "\n".join(valeur for valeur in (entete, contexte) if valeur)
    corps = "\n\n".join(
        valeur
        for valeur in (
            _texte(offre.get("description")),
            _texte(offre.get("description_entreprise")),
        )
        if valeur
    )
    taille_corps = max(200, taille - len(prefixe) - 1)
    morceaux = _morceaux(corps, taille_corps, chevauchement) or [""]

    passages = []
    for index, morceau in enumerate(morceaux):
        passages.append(
            {
                "id_passage": f"{id_offre}#{index}",
                "id_offre": id_offre,
                "texte": ("\n".join((prefixe, morceau))).strip()
                or "(offre sans texte)",
                "titre": _texte(offre.get("titre")),
                "entreprise": _texte(offre.get("entreprise")),
                "lieu": _texte(offre.get("lieu")),
                "url": _texte(offre.get("url")),
                "source": _texte(offre.get("source")),
            }
        )
    return passages


def fusionner_rrf(
    classements: Iterable[Iterable[str]], *, candidats: int = K_CANDIDATS
) -> list[tuple[str, float]]:
    """Fusionne des classements par Reciprocal Rank Fusion, rangs à partir de 1."""
    scores: dict[str, float] = {}
    for classement in classements:
        for rang, identifiant in enumerate(list(classement)[:candidats], start=1):
            scores[identifiant] = scores.get(identifiant, 0.0) + 1 / (K_RRF + rang)
    return sorted(scores.items(), key=lambda element: (-element[1], element[0]))


def _metadonnees(passage: dict) -> dict:
    return {
        cle: passage[cle]
        for cle in ("id_offre", "titre", "entreprise", "lieu", "url", "source")
    }


class IndexHybride:
    """Passages indexés à la fois par BM25 et par Chroma, interrogeables ensemble."""

    def __init__(
        self,
        offres: Iterable[dict],
        client_embeddings: Any,
        *,
        chemin_cache: str | Path | None = CHEMIN_CACHE_DEFAUT,
    ) -> None:
        self.passages = [
            passage for offre in offres for passage in decouper_offre(offre)
        ]
        self._passages_par_id = {
            passage["id_passage"]: passage for passage in self.passages
        }
        self._bm25 = (
            BM25Okapi([tokeniser(passage["texte"]) for passage in self.passages])
            if self.passages
            else None
        )
        self._client_embeddings = client_embeddings
        self._collection = self._preparer_collection(chemin_cache)

    def _preparer_collection(self, chemin_cache: str | Path | None):
        contenu = json.dumps(
            [self._passages_par_id[identifiant] for identifiant in self._passages_par_id],
            ensure_ascii=False,
            sort_keys=True,
        )
        modele = str(getattr(self._client_embeddings, "modele_embedding", ""))
        empreinte = hashlib.sha1(
            (contenu + modele).encode("utf-8")
        ).hexdigest()[:12]
        nom = f"offres-{empreinte}"

        reglages = chromadb.Settings(anonymized_telemetry=False)
        if chemin_cache is None:
            client = chromadb.EphemeralClient(settings=reglages)
        else:
            client = chromadb.PersistentClient(
                path=str(chemin_cache), settings=reglages
            )
        collection = client.get_or_create_collection(nom, embedding_function=None)
        if collection.count() != len(self.passages):
            if collection.count():
                client.delete_collection(nom)
                collection = client.create_collection(nom, embedding_function=None)
            self._indexer(collection)
        return collection

    def _indexer(self, collection) -> None:
        if not self.passages:
            return
        textes = [passage["texte"] for passage in self.passages]
        vecteurs: list[list[float]] = []
        for debut in range(0, len(textes), TAILLE_LOT_EMBEDDINGS):
            vecteurs.extend(
                self._client_embeddings.embeddings(
                    textes[debut : debut + TAILLE_LOT_EMBEDDINGS]
                )
            )
        collection.add(
            ids=[passage["id_passage"] for passage in self.passages],
            documents=textes,
            metadatas=[_metadonnees(passage) for passage in self.passages],
            embeddings=vecteurs,
        )

    def _classer_lexical(
        self, question: str, k: int
    ) -> tuple[list[str], dict[str, float]]:
        scores = self._bm25.get_scores(tokeniser(question))
        paires = sorted(
            (
                (score, passage["id_passage"])
                for score, passage in zip(scores, self.passages)
                if score > 0
            ),
            key=lambda paire: (-paire[0], paire[1]),
        )[:k]
        return (
            [identifiant for _, identifiant in paires],
            {identifiant: score for score, identifiant in paires},
        )

    def _classer_dense(
        self, question: str, k: int
    ) -> tuple[list[str], dict[str, float]]:
        vecteur = self._client_embeddings.embeddings([question])[0]
        resultat = self._collection.query(
            query_embeddings=[vecteur],
            n_results=min(k, len(self.passages)),
            include=["distances"],
        )
        identifiants = list(resultat["ids"][0])
        distances = dict(zip(identifiants, resultat["distances"][0]))
        return identifiants, distances

    def rechercher(
        self, question: str, k: int = K_CANDIDATS, top: int = TOP_DEFAUT
    ) -> list[dict]:
        """Retourne les passages les plus pertinents, enrichis pour les citations."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question de recherche est vide.")
        if not self.passages or k <= 0 or top <= 0:
            return []
        k = min(k, len(self.passages))

        ids_denses, distances = self._classer_dense(question, k)
        ids_lexicaux, scores_lexicaux = self._classer_lexical(question, k)
        rangs_denses = {
            identifiant: rang
            for rang, identifiant in enumerate(ids_denses, start=1)
        }
        rangs_lexicaux = {
            identifiant: rang
            for rang, identifiant in enumerate(ids_lexicaux, start=1)
        }

        resultats = []
        for id_passage, score in fusionner_rrf(
            [ids_denses, ids_lexicaux], candidats=k
        )[:top]:
            resultats.append(
                {
                    **self._passages_par_id[id_passage],
                    "score": score,
                    "rang_dense": rangs_denses.get(id_passage),
                    "rang_lexical": rangs_lexicaux.get(id_passage),
                    "distance_dense": distances.get(id_passage),
                    "score_lexical": scores_lexicaux.get(id_passage),
                }
            )
        return resultats
