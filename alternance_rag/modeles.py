"""Client minimal d'OpenCode Go pour les embeddings et le chat."""

import json
from dataclasses import dataclass, field
from typing import Any, Sequence

import openai
from openai import OpenAI

from alternance_rag import __version__
from alternance_rag.configuration import Configuration

USER_AGENT = f"alternance-rag/{__version__}"
SESSION_DEFAUT = "alternance-rag"
DELAI_REQUETE = 60.0


class ErreurModele(Exception):
    """Erreur explicite d'un appel aux modèles OpenCode Go."""


@dataclass
class ReponseChat:
    """Réponse textuelle du chat, avec outils et consommation éventuels."""

    texte: str
    appels_outils: list[dict] = field(default_factory=list)
    usage: dict = field(default_factory=dict)


def _erreur(action: str, exc: openai.OpenAIError) -> ErreurModele:
    """Traduit une erreur du SDK en message clair, sans jamais citer la clé."""
    if isinstance(exc, openai.APITimeoutError):
        return ErreurModele(
            f"Délai dépassé pendant l'appel {action} à OpenCode Go."
        )
    if isinstance(exc, openai.APIConnectionError):
        return ErreurModele(
            f"Impossible de joindre OpenCode Go pour {action}. "
            "Vérifiez la connexion réseau."
        )
    if isinstance(exc, openai.APIStatusError):
        statut = exc.status_code
        if statut == 401:
            return ErreurModele(
                "Clé OPENAI_API_KEY refusée par OpenCode Go (HTTP 401)."
            )
        if statut == 429:
            return ErreurModele(
                "Quota ou limite de débit d'OpenCode Go dépassé (HTTP 429). "
                "Réessayez plus tard."
            )
        return ErreurModele(
            f"Erreur HTTP {statut} d'OpenCode Go pendant {action}."
        )
    return ErreurModele(f"Échec de l'appel {action} à OpenCode Go.")


class ClientModeles:
    """Deux clients OpenAI SDK : chat et embeddings, avec un seul secret."""

    def __init__(
        self,
        configuration: Configuration,
        *,
        client_chat: Any | None = None,
        client_embeddings: Any | None = None,
        session: str = SESSION_DEFAUT,
    ) -> None:
        if not configuration.openai_api_key:
            raise ErreurModele(
                "Clé OPENAI_API_KEY absente : renseignez-la dans .env "
                "pour appeler OpenCode Go."
            )
        self.modele_chat = configuration.openai_chat_model
        self.modele_embedding = configuration.openai_embedding_model
        self.session = session
        en_tetes = {"User-Agent": USER_AGENT}
        commun = {
            "api_key": configuration.openai_api_key,
            "default_headers": en_tetes,
            "timeout": DELAI_REQUETE,
        }
        self._client_chat = client_chat or OpenAI(
            base_url=configuration.openai_base_url, **commun
        )
        self._client_embeddings = client_embeddings or OpenAI(
            base_url=configuration.openai_embedding_base_url, **commun
        )

    def embeddings(self, textes: Sequence[str]) -> list[list[float]]:
        """Calcule les vecteurs d'une liste de textes, dans l'ordre fourni."""
        textes = list(textes)
        if not textes:
            return []
        try:
            reponse = self._client_embeddings.embeddings.create(
                model=self.modele_embedding, input=textes
            )
        except openai.OpenAIError as exc:
            raise _erreur("des embeddings", exc) from exc
        donnees = sorted(reponse.data, key=lambda element: element.index)
        return [list(element.embedding) for element in donnees]

    def chat(
        self, messages: Sequence[dict], *, outils: Sequence[dict] | None = None
    ) -> ReponseChat:
        """Envoie une conversation et retourne texte, appels d'outils et usage."""
        parametres: dict[str, Any] = {
            "model": self.modele_chat,
            "messages": list(messages),
            "reasoning_effort": "low",
            "extra_headers": {"x-opencode-session": self.session},
        }
        if outils:
            parametres["tools"] = list(outils)

        try:
            reponse = self._client_chat.chat.completions.create(**parametres)
        except openai.OpenAIError as exc:
            raise _erreur("du chat", exc) from exc

        choix = reponse.choices[0] if reponse.choices else None
        message = choix.message if choix else None
        contenu = getattr(message, "content", None)
        texte = contenu if isinstance(contenu, str) else ""

        appels = []
        for appel in getattr(message, "tool_calls", None) or []:
            fonction = appel.function
            try:
                arguments = json.loads(fonction.arguments or "{}")
            except (json.JSONDecodeError, TypeError):
                arguments = {}
            if not isinstance(arguments, dict):
                arguments = {}
            appels.append(
                {"id": appel.id, "nom": fonction.name, "arguments": arguments}
            )

        usage: dict[str, int] = {}
        consommation = getattr(reponse, "usage", None)
        if consommation is not None:
            for champ in ("prompt_tokens", "completion_tokens", "total_tokens"):
                usage[champ] = getattr(consommation, champ, 0) or 0

        return ReponseChat(texte=texte, appels_outils=appels, usage=usage)
