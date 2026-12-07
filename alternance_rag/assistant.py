"""Assistant d'alternance : N0 chat seul, N1 RAG, N2 agent, N3 reranking."""

import json
import re
from dataclasses import dataclass, field

NIVEAUX = ("N0", "N1", "N2", "N3")
MAX_OFFRES = 5
K_CANDIDATS = 20

PROMPT_BASE = """Tu es un assistant spécialisé dans la recherche d'alternance en France.
Règles :
- Réponds à partir du CV et des offres fournis ; n'invente ni offre, ni fait, ni URL.
- Recommande au maximum 5 offres, classées de la plus pertinente à la moins pertinente.
- Cite chaque fait avec l'identifiant de l'offre entre crochets, par exemple [ID_OFFRE].
- Donne l'URL de l'offre quand elle est disponible.
- Si l'information demandée est absente, réponds explicitement « Je ne sais pas ».
- Si la demande est ambiguë, pose UNE seule question de clarification au lieu de supposer.
- Réponds en français, de façon concise et factuelle."""

PROMPT_RERANK = """Tu classes des offres d'alternance pour une question donnée.
Réponds uniquement par un tableau JSON d'identifiants, du plus pertinent au moins pertinent,
sans texte autour. Utilise exclusivement les identifiants des offres candidates."""

CHAMPS_OFFRE = (
    "id_offre",
    "titre",
    "entreprise",
    "lieu",
    "url",
    "source",
    "type_contrat",
    "diplome_requis",
    "niveau_diplome",
    "niveau_diplome_europeen",
    "mode_travail",
    "duree_mois",
    "departement",
    "date_publication",
    "date_debut",
    "romes",
    "description",
    "description_entreprise",
)


@dataclass
class ReponseAssistant:
    """Réponse structurée d'un niveau, avec offres retenues et consommation."""

    texte: str
    niveau: str
    ids_retrouves: list[str] = field(default_factory=list)
    offres: list[dict] = field(default_factory=list)
    outils_utilises: list[str] = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    etapes: list[dict] = field(default_factory=list)
    avertissements: list[dict] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)


def _texte(valeur) -> str:
    return valeur.strip() if isinstance(valeur, str) else ""


def date_lisible(valeur) -> str:
    """Réduit une date ISO à AAAA-MM-JJ, sinon renvoie le texte tel quel."""
    texte = _texte(valeur)
    return texte[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", texte) else texte


def texte_liste(valeur) -> list[str]:
    """Normalise un champ texte ou liste de textes en liste de chaînes."""
    if isinstance(valeur, str):
        return [valeur.strip()] if valeur.strip() else []
    if isinstance(valeur, list):
        return [element.strip() for element in valeur if _texte(element)]
    return []


def type_contrat_lisible(offre: dict) -> str:
    """Affiche un type de contrat chaîne ou liste sous forme lisible."""
    return ", ".join(texte_liste(offre.get("type_contrat")))


def diplome_lisible(offre: dict) -> str:
    """Affiche le diplôme, avec le niveau européen quand il existe."""
    diplome = _texte(offre.get("diplome_requis")) or _texte(
        offre.get("niveau_diplome")
    )
    europeen = _texte(offre.get("niveau_diplome_europeen"))
    if europeen:
        return f"{diplome} (niveau {europeen})" if diplome else f"niveau {europeen}"
    return diplome


def additionner_usage(usage: dict, autre: dict) -> dict:
    """Additionne deux consommations de tokens sans modifier les entrées."""
    resultat = dict(usage)
    for champ, valeur in (autre or {}).items():
        if isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
            resultat[champ] = resultat.get(champ, 0) + valeur
    return resultat


def rechercher_passages(index, question: str, texte_cv: str = "") -> list[dict]:
    """Recherche hybride de référence : question et CV, 20 candidats maximum."""
    requete = f"{question}\n{texte_cv}".strip()
    return index.rechercher(requete, k=K_CANDIDATS, top=K_CANDIDATS)


def retenir_offres(passages, corpus, maximum: int = MAX_OFFRES) -> list[dict]:
    """Déduplique les passages par offre en gardant le meilleur rang."""
    par_id = corpus if isinstance(corpus, dict) else {
        offre["id_offre"]: offre
        for offre in corpus
        if offre.get("id_offre")
    }
    passages_par_offre: dict[str, list[str]] = {}
    premier_passage: dict[str, dict] = {}
    for passage in passages:
        id_offre = passage.get("id_offre")
        if not id_offre:
            continue
        if id_offre not in passages_par_offre:
            passages_par_offre[id_offre] = []
            premier_passage[id_offre] = passage
        textes = passages_par_offre[id_offre]
        texte = passage.get("texte")
        if isinstance(texte, str) and texte.strip() and len(textes) < 2:
            textes.append(texte)

    offres = []
    for id_offre in list(passages_par_offre)[:maximum]:
        base = par_id.get(id_offre, {})
        source = premier_passage[id_offre]
        offre = {champ: base.get(champ) for champ in CHAMPS_OFFRE}
        for champ in ("titre", "entreprise", "lieu", "url", "source"):
            offre[champ] = offre.get(champ) or source.get(champ) or ""
        offre["diplome"] = diplome_lisible({**source, **base})
        offre["passages"] = passages_par_offre[id_offre]
        offres.append(offre)
    return offres


def construire_contexte_offres(offres) -> str:
    """Sérialise les offres et passages en JSON borné pour le prompt."""
    contenu = []
    for rang, offre in enumerate(offres, start=1):
        contenu.append(
            {
                "rang": rang,
                "id_offre": offre.get("id_offre"),
                "titre": offre.get("titre") or "",
                "entreprise": offre.get("entreprise") or "",
                "lieu": offre.get("lieu") or "",
                "url": offre.get("url") or "",
                "type_contrat": type_contrat_lisible(offre),
                "diplome": diplome_lisible(offre),
                "mode_travail": offre.get("mode_travail") or "",
                "duree_mois": offre.get("duree_mois"),
                "departement": offre.get("departement") or "",
                "date_publication": date_lisible(offre.get("date_publication")),
                "date_debut": date_lisible(offre.get("date_debut")),
                "romes": ", ".join(texte_liste(offre.get("romes"))),
                "passages": [
                    texte[:1200]
                    for texte in offre.get("passages") or []
                    if isinstance(texte, str)
                ],
            }
        )
    return json.dumps(contenu, ensure_ascii=False)


_CITATION = re.compile(r"\[([^\[\]\n]{1,120})\]")
_ID_OFFRE = re.compile(r"^[\w.-]+:[\w.-]+$")
_ID_SYNTHETIQUE = re.compile(r"^ALT-\d{4}-\d{3}$")


def extraire_citations(texte: str, ids_valides) -> list[str]:
    """Extrait les identifiants cités, valides ou inventés, dans l'ordre d'apparition."""
    if not isinstance(texte, str):
        return []
    valides = set(ids_valides)
    trouves: dict[str, int] = {}
    for correspondance in _CITATION.finditer(texte):
        candidat = correspondance.group(1).strip()
        if (
            candidat in valides
            or _ID_OFFRE.match(candidat)
            or _ID_SYNTHETIQUE.match(candidat)
        ):
            trouves.setdefault(candidat, correspondance.start())
    for identifiant in valides:
        position = texte.find(identifiant)
        if position >= 0:
            trouves.setdefault(identifiant, position)
    return sorted(trouves, key=trouves.get)


def _lire_selection(texte, ids_candidats, attendu: int):
    """Valide strictement la sortie JSON du reranker, ou retourne None."""
    if not isinstance(texte, str):
        return None
    texte = texte.strip()
    if texte.startswith("```"):
        texte = re.sub(r"^```[a-zA-Z]*\s*", "", texte)
        texte = re.sub(r"\s*```$", "", texte).strip()
    try:
        valeur = json.loads(texte)
    except json.JSONDecodeError:
        return None
    if not isinstance(valeur, list) or len(valeur) != attendu:
        return None
    if any(not isinstance(identifiant, str) for identifiant in valeur):
        return None
    if len(set(valeur)) != len(valeur):
        return None
    if any(identifiant not in ids_candidats for identifiant in valeur):
        return None
    return valeur


class AssistantAlternance:
    """Quatre stratégies partageant le même modèle, prompt de base et CV."""

    def __init__(self, offres, client, index, maximum: int = MAX_OFFRES) -> None:
        self.offres = list(offres)
        self.client = client
        self.index = index
        self.maximum = maximum
        self._par_id = {
            offre["id_offre"]: offre
            for offre in self.offres
            if offre.get("id_offre")
        }
        self.ids_corpus = list(self._par_id)

    def repondre(
        self, question: str, texte_cv: str = "", niveau: str = "N1"
    ) -> ReponseAssistant:
        """Répond à une question selon le niveau demandé."""
        if not isinstance(niveau, str) or niveau not in NIVEAUX:
            raise ValueError(
                f"Niveau inconnu : {niveau!r}. Niveaux acceptés : {', '.join(NIVEAUX)}."
            )
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question est vide.")
        if texte_cv is None:
            texte_cv = ""
        if not isinstance(texte_cv, str):
            raise ValueError("Le CV doit être fourni sous forme de texte.")

        if niveau == "N2":
            from alternance_rag.agent import AgentOffres

            return AgentOffres(
                self.offres,
                self.client,
                self.index,
                texte_cv=texte_cv,
                maximum=self.maximum,
            ).repondre(question)

        avertissements: list[dict] = []
        usage: dict = {}
        etapes: list[dict] = []

        if niveau == "N0":
            offres = []
        else:
            passages = rechercher_passages(self.index, question, texte_cv)
            candidats = retenir_offres(
                passages, self._par_id, maximum=K_CANDIDATS
            )
            etapes.append(
                {
                    "etape": "recherche",
                    "candidats": len(candidats),
                    "passages": len(passages),
                }
            )
            if niveau == "N3":
                offres, usage_rerank, avertissement = self._reranger(
                    question, texte_cv, candidats
                )
                usage = additionner_usage(usage, usage_rerank)
                etapes.append(
                    {
                        "etape": "reranking",
                        "candidats": len(candidats),
                        "retenus": len(offres),
                    }
                )
                if avertissement is not None:
                    avertissements.append(avertissement)
            else:
                offres = candidats[: self.maximum]

        messages = self._messages(question, texte_cv, niveau, offres)
        reponse = self.client.chat(messages)
        usage = additionner_usage(usage, reponse.usage)
        etapes.append({"etape": "reponse"})
        texte = reponse.texte.strip() or "Je ne sais pas."

        return ReponseAssistant(
            texte=texte,
            niveau=niveau,
            ids_retrouves=[offre["id_offre"] for offre in offres],
            offres=offres,
            usage=usage,
            etapes=etapes,
            avertissements=avertissements,
            citations=extraire_citations(texte, self.ids_corpus),
        )

    def _messages(self, question: str, texte_cv: str, niveau: str, offres) -> list[dict]:
        if niveau == "N0":
            informations = (
                "Aucune offre ne t'est fournie pour ce niveau. "
                "Réponds à partir du CV seul et n'invente aucune offre."
            )
        else:
            informations = (
                "Offres disponibles (JSON, du plus pertinent au moins pertinent) :\n"
                + construire_contexte_offres(offres)
            )
        contenu = (
            f"CV :\n{texte_cv or '(CV non fourni)'}\n\n"
            f"{informations}\n\n"
            f"Question : {question.strip()}"
        )
        return [
            {"role": "system", "content": PROMPT_BASE},
            {"role": "user", "content": contenu},
        ]

    def _reranger(self, question: str, texte_cv: str, candidats: list[dict]):
        """Reranking LLM du vivier N1 ; repli déterministe sur l'ordre RRF."""
        attendu = min(self.maximum, len(candidats))
        if attendu == 0:
            return [], {}, None

        ids_candidats = [offre["id_offre"] for offre in candidats]
        contenu = (
            f"Question : {question.strip()}\n"
            f"CV : {texte_cv[:2000] or '(CV non fourni)'}\n"
            f"Offres candidates :\n{construire_contexte_offres(candidats)}\n\n"
            f"Classe les {attendu} offres les plus pertinentes et réponds par "
            "un tableau JSON de leurs identifiants."
        )
        reponse = self.client.chat(
            [
                {"role": "system", "content": PROMPT_RERANK},
                {"role": "user", "content": contenu},
            ]
        )
        selection = _lire_selection(reponse.texte, ids_candidats, attendu)
        if selection is None:
            avertissement = {
                "etape": "reranking",
                "message": (
                    "Sortie du reranker invalide ou identifiants inconnus : "
                    "ordre RRF de la recherche conservé."
                ),
            }
            return candidats[: self.maximum], reponse.usage, avertissement

        par_id = {offre["id_offre"]: offre for offre in candidats}
        return [par_id[identifiant] for identifiant in selection], reponse.usage, None
