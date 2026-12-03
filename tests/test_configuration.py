from alternance_rag import configuration


def _sans_dotenv(monkeypatch):
    monkeypatch.setattr(configuration, "load_dotenv", lambda: None)


def test_valeurs_par_defaut(monkeypatch):
    _sans_dotenv(monkeypatch)
    for nom in (
        "LBA_API_KEY",
        "OPENAI_API_KEY",
        "OPENAI_BASE_URL",
        "OPENAI_EMBEDDING_BASE_URL",
        "OPENAI_CHAT_MODEL",
        "OPENAI_EMBEDDING_MODEL",
    ):
        monkeypatch.delenv(nom, raising=False)

    config = configuration.Configuration.depuis_environnement()

    assert config.lba_api_key is None
    assert config.openai_api_key is None
    assert config.openai_base_url == "https://opencode.ai/inference/go/v1"
    assert (
        config.openai_embedding_base_url
        == "https://opencode.ai/inference/go/openai/v1"
    )
    assert config.openai_chat_model == "deepseek-v4.1-flash"
    assert config.openai_embedding_model == "text-embedding-3-small"


def test_valeurs_surchargees(monkeypatch):
    _sans_dotenv(monkeypatch)
    monkeypatch.setenv("LBA_API_KEY", "cle-lba")
    monkeypatch.setenv("OPENAI_API_KEY", "cle-openai")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:1234/v1")
    monkeypatch.setenv("OPENAI_EMBEDDING_BASE_URL", "http://localhost:1234/embeddings")
    monkeypatch.setenv("OPENAI_CHAT_MODEL", "modele-local")
    monkeypatch.setenv("OPENAI_EMBEDDING_MODEL", "modele-embedding")

    config = configuration.Configuration.depuis_environnement()

    assert config.lba_api_key == "cle-lba"
    assert config.openai_api_key == "cle-openai"
    assert config.openai_base_url == "http://localhost:1234/v1"
    assert config.openai_embedding_base_url == "http://localhost:1234/embeddings"
    assert config.openai_chat_model == "modele-local"
    assert config.openai_embedding_model == "modele-embedding"


def test_variable_vide_traitee_comme_absente(monkeypatch):
    _sans_dotenv(monkeypatch)
    monkeypatch.setenv("LBA_API_KEY", "   ")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.setenv("OPENAI_EMBEDDING_BASE_URL", "   ")

    config = configuration.Configuration.depuis_environnement()

    assert config.lba_api_key is None
    assert config.openai_base_url == "https://opencode.ai/inference/go/v1"
    assert (
        config.openai_embedding_base_url
        == "https://opencode.ai/inference/go/openai/v1"
    )
