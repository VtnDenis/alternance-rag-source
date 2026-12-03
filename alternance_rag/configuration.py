"""Configuration centrale, lue depuis l'environnement et le fichier .env local."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

URL_OPENAI_DEFAUT = "https://opencode.ai/inference/go/v1"
URL_EMBEDDING_DEFAUT = "https://opencode.ai/inference/go/openai/v1"
MODELE_CHAT_DEFAUT = "deepseek-v4.1-flash"
MODELE_EMBEDDING_DEFAUT = "text-embedding-3-small"


def _variable(nom: str) -> str | None:
    """Retourne une variable nettoyée, ou None si elle est absente ou vide."""
    valeur = os.getenv(nom, "").strip()
    return valeur or None


@dataclass(frozen=True)
class Configuration:
    """Paramètres nécessaires aux tranches suivantes, sans secret en dur."""

    lba_api_key: str | None
    openai_api_key: str | None
    openai_base_url: str
    openai_embedding_base_url: str
    openai_chat_model: str
    openai_embedding_model: str

    @classmethod
    def depuis_environnement(cls) -> "Configuration":
        load_dotenv()
        return cls(
            lba_api_key=_variable("LBA_API_KEY"),
            openai_api_key=_variable("OPENAI_API_KEY"),
            openai_base_url=_variable("OPENAI_BASE_URL") or URL_OPENAI_DEFAUT,
            openai_embedding_base_url=_variable("OPENAI_EMBEDDING_BASE_URL")
            or URL_EMBEDDING_DEFAUT,
            openai_chat_model=_variable("OPENAI_CHAT_MODEL") or MODELE_CHAT_DEFAUT,
            openai_embedding_model=_variable("OPENAI_EMBEDDING_MODEL")
            or MODELE_EMBEDDING_DEFAUT,
        )
