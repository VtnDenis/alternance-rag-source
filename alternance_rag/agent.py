"""Agent N2 : trois outils locaux exécutés dans une boucle bornée."""

import json
import unicodedata

from alternance_rag.assistant import (
    MAX_OFFRES,
    PROMPT_BASE,
    ReponseAssistant,
    additionner_usage,
    diplome_lisible,
    extraire_citations,
    rechercher_passages,
    retenir_offres,
    texte_liste,
    type_contrat_lisible,
)

MAX_APPELS = 6
MAX_FILTRES = 50

OUTILS = [
    {
        "type": "function",
        "function": {
            "name": "rechercher_offres",
            "description": (
                "Recherche les offres du corpus les plus pertinentes pour une "
                "requête en texte libre, en tenant compte du CV. Retourne au "
                "plus 5 offres avec leurs passages."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "requete": {
                        "type": "string",
                        "description": "Mots-clés ou question décrivant l'offre cherchée.",
                    },
                    "top": {
                        "type": "integer",
                        "description": "Nombre d'offres à retourner, entre 1 et 5.",
                    },
                },
                "required": ["requete"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "filtrer_offres",
            "description": (
                "Filtre les offres du corpus sur des champs structurés : "
                "département, mode de travail, diplôme, type de contrat et "
                "durée maximale en mois. Retourne au plus 50 offres."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "departement": {
                        "type": "string",
                        "description": "Département français, par exemple 75 ou 2A.",
                    },
                    "mode_travail": {
                        "type": "string",
                        "description": "Mode de travail : présentiel, télétravail ou hybride.",
                    },
                    "diplome_requis": {
                        "type": "string",
                        "description": "Diplôme ou niveau recherché, par exemple Master ou Licence.",
                    },
                    "type_contrat": {
                        "type": "string",
                        "description": "Type de contrat, par exemple Apprentissage.",
                    },
                    "duree_max_mois": {
                        "type": "number",
                        "description": "Durée maximale du contrat en mois.",
                    },
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "comparer_offres",
            "description": (
                "Retourne les champs utiles et les URLs d'offres précises, pour "
                "les comparer. Refuse les identifiants inconnus."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ids_offres": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Identifiants exacts des offres à comparer.",
                    }
                },
                "required": ["ids_offres"],
                "additionalProperties": False,
            },
        },
    },
]

PROMPT_AGENT = (
    PROMPT_BASE
    + """

Tu disposes de trois outils : rechercher_offres, filtrer_offres et comparer_offres.
Utilise-les dès qu'une question porte sur les offres ; tu peux enchaîner plusieurs
appels avant de répondre. Ne réponds jamais sur une offre que les outils ne t'ont pas
retournée."""
)

NOMS_OUTILS = {outil["function"]["name"] for outil in OUTILS}


def _normaliser(valeur) -> str:
    """Minuscules sans accents, pour comparer les champs structurés."""
    texte = unicodedata.normalize("NFKD", str(valeur).strip().casefold())
    return "".join(caractere for caractere in texte if not unicodedata.combining(caractere))


def _nombre(valeur):
    if isinstance(valeur, bool) or valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    if isinstance(valeur, str):
        try:
            return float(valeur.strip().replace(",", "."))
        except ValueError:
            return None
    return None


def _entier(valeur):
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, int):
        return valeur
    if isinstance(valeur, float) and valeur.is_integer():
        return int(valeur)
    if isinstance(valeur, str) and valeur.strip().isdigit():
        return int(valeur.strip())
    return None


class ExecuteurOutils:
    """Exécution locale et déterministe des trois outils exposés au modèle."""

    def __init__(self, offres, index, texte_cv: str = "", maximum: int = MAX_OFFRES):
        self.offres = list(offres)
        self.index = index
        self.texte_cv = texte_cv
        self.maximum = maximum
        self._par_id = {
            offre["id_offre"]: offre
            for offre in self.offres
            if offre.get("id_offre")
        }

    def executer(self, nom, arguments) -> dict:
        methodes = {
            "rechercher_offres": self.rechercher_offres,
            "filtrer_offres": self.filtrer_offres,
            "comparer_offres": self.comparer_offres,
        }
        methode = methodes.get(nom)
        if methode is None:
            return {"erreur": f"Outil inconnu : {nom}."}
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return {"erreur": "Les arguments doivent être un objet JSON."}
        try:
            return methode(**arguments)
        except TypeError as exc:
            return {"erreur": f"Arguments invalides pour {nom} : {exc}"}
        except ValueError as exc:
            return {"erreur": str(exc)}

    def rechercher_offres(self, requete=None, top=5) -> dict:
        if not isinstance(requete, str) or not requete.strip():
            return {"erreur": "La requête de recherche est vide."}
        top = _entier(top)
        if top is None or not 1 <= top <= self.maximum:
            return {"erreur": f"Le paramètre top doit être un entier entre 1 et {self.maximum}."}
        passages = rechercher_passages(self.index, requete.strip(), self.texte_cv)
        offres = retenir_offres(passages, self._par_id, maximum=top)
        return {
            "offres": [
                self._resume(offre, passages=offre.get("passages"))
                for offre in offres
            ]
        }

    def filtrer_offres(
        self,
        departement=None,
        mode_travail=None,
        diplome_requis=None,
        type_contrat=None,
        duree_max_mois=None,
    ) -> dict:
        for nom, valeur in (
            ("departement", departement),
            ("mode_travail", mode_travail),
            ("diplome_requis", diplome_requis),
            ("type_contrat", type_contrat),
        ):
            if valeur is not None and not isinstance(valeur, str):
                return {"erreur": f"Le paramètre {nom} doit être une chaîne."}
        duree_max = None
        if duree_max_mois is not None:
            duree_max = _nombre(duree_max_mois)
            if duree_max is None:
                return {"erreur": "Le paramètre duree_max_mois doit être un nombre."}

        dep = _normaliser(departement) if departement else None
        mode = _normaliser(mode_travail) if mode_travail else None
        diplome = _normaliser(diplome_requis) if diplome_requis else None
        contrat = _normaliser(type_contrat) if type_contrat else None

        resultats = []
        for offre in self.offres:
            if dep is not None:
                valeur = offre.get("departement")
                if valeur is None or _normaliser(valeur) != dep:
                    continue
            if mode is not None:
                valeur = offre.get("mode_travail")
                if valeur is None or _normaliser(valeur) != mode:
                    continue
            if diplome is not None:
                valeurs = [
                    offre.get("diplome_requis"),
                    offre.get("niveau_diplome"),
                    offre.get("niveau_diplome_europeen"),
                ]
                textes = [_normaliser(valeur) for valeur in valeurs if valeur]
                if not any(diplome in texte or texte in diplome for texte in textes):
                    continue
            if contrat is not None:
                contrats = [_normaliser(valeur) for valeur in texte_liste(offre.get("type_contrat"))]
                if not any(contrat in valeur or valeur in contrat for valeur in contrats):
                    continue
            if duree_max is not None:
                duree = _nombre(offre.get("duree_mois"))
                if duree is None or duree > duree_max:
                    continue
            resultats.append(offre)

        return {
            "nombre": len(resultats),
            "offres": [
                self._resume(offre, description=offre.get("description"))
                for offre in resultats[:MAX_FILTRES]
            ],
        }

    def comparer_offres(self, ids_offres=None) -> dict:
        if isinstance(ids_offres, str):
            ids_offres = [ids_offres]
        if not isinstance(ids_offres, list) or not ids_offres:
            return {"erreur": "Le paramètre ids_offres doit être une liste non vide."}
        ids = []
        for identifiant in ids_offres:
            if not isinstance(identifiant, str) or not identifiant.strip():
                return {"erreur": "Chaque identifiant d'offre doit être une chaîne."}
            identifiant = identifiant.strip()
            if identifiant not in ids:
                ids.append(identifiant)
        inconnus = [identifiant for identifiant in ids if identifiant not in self._par_id]
        if inconnus:
            return {
                "erreur": "Identifiants inconnus : " + ", ".join(inconnus),
                "ids_inconnus": inconnus,
            }
        return {
            "offres": [
                self._resume(
                    self._par_id[identifiant],
                    description=self._par_id[identifiant].get("description"),
                )
                for identifiant in ids
            ]
        }

    def _resume(self, offre: dict, passages=None, description=None) -> dict:
        resultat = {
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
            "date_publication": offre.get("date_publication"),
            "date_debut": offre.get("date_debut"),
            "romes": texte_liste(offre.get("romes")),
        }
        if description is not None:
            resultat["description"] = str(description)[:800]
        if passages:
            resultat["passages"] = [
                texte[:1200]
                for texte in passages
                if isinstance(texte, str) and texte.strip()
            ][:2]
        return resultat


class AgentOffres:
    """Boucle d'agent N2, limitée à six appels au modèle."""

    def __init__(
        self,
        offres,
        client,
        index,
        texte_cv: str = "",
        maximum: int = MAX_OFFRES,
        max_appels: int = MAX_APPELS,
    ) -> None:
        self.client = client
        self.maximum = maximum
        self.max_appels = max_appels
        self.texte_cv = texte_cv
        self.identifiants = [
            offre["id_offre"] for offre in offres if offre.get("id_offre")
        ]
        self.executeur = ExecuteurOutils(offres, index, texte_cv, maximum)

    def repondre(self, question: str) -> ReponseAssistant:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question est vide.")

        messages = [
            {"role": "system", "content": PROMPT_AGENT},
            {
                "role": "user",
                "content": (
                    f"CV :\n{self.texte_cv or '(CV non fourni)'}\n\n"
                    f"Question : {question.strip()}"
                ),
            },
        ]
        offres_vues: dict[str, dict] = {}
        outils: list[str] = []
        usage: dict = {}
        etapes: list[dict] = []
        avertissements: list[dict] = []
        texte = ""
        termine = False
        derniere = None

        for numero in range(1, self.max_appels + 1):
            reponse = self.client.chat(messages, outils=OUTILS)
            derniere = reponse
            usage = additionner_usage(usage, reponse.usage)

            if not reponse.appels_outils:
                termine = True
                texte = (reponse.texte or "").strip()
                etapes.append({"etape": "reponse", "appel": numero})
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": reponse.texte or None,
                    "tool_calls": [
                        {
                            "id": appel.get("id"),
                            "type": "function",
                            "function": {
                                "name": appel.get("nom"),
                                "arguments": json.dumps(
                                    appel.get("arguments") or {}, ensure_ascii=False
                                ),
                            },
                        }
                        for appel in reponse.appels_outils
                    ],
                }
            )

            for appel in reponse.appels_outils:
                nom = appel.get("nom")
                resultat = self.executeur.executer(
                    nom, appel.get("arguments") or {}
                )
                if nom and nom in NOMS_OUTILS and nom not in outils:
                    outils.append(nom)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": appel.get("id"),
                        "content": json.dumps(resultat, ensure_ascii=False),
                    }
                )
                etapes.append({"etape": "outil", "nom": nom})
                if isinstance(resultat, dict):
                    for offre in resultat.get("offres", []):
                        identifiant = offre.get("id_offre")
                        if (
                            identifiant
                            and identifiant not in offres_vues
                            and len(offres_vues) < self.maximum
                        ):
                            offres_vues[identifiant] = offre

        if not termine:
            texte = (derniere.texte or "").strip() if derniere else ""
            avertissements.append(
                {
                    "etape": "agent",
                    "message": (
                        f"Limite de {self.max_appels} appels au modèle atteinte "
                        "sans réponse finale."
                    ),
                }
            )
        if not texte:
            texte = "Je ne sais pas."

        offres = list(offres_vues.values())
        return ReponseAssistant(
            texte=texte,
            niveau="N2",
            ids_retrouves=[offre["id_offre"] for offre in offres],
            offres=offres,
            outils_utilises=outils,
            usage=usage,
            etapes=etapes,
            avertissements=avertissements,
            citations=extraire_citations(texte, self.identifiants),
        )
