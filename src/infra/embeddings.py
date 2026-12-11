from functools import lru_cache

from dotenv import load_dotenv
from google.genai.types import HttpOptions, HttpRetryOptions
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()


class BoundedGoogleEmbeddings(GoogleGenerativeAIEmbeddings):
    def _build_config(self, **kwargs):
        config = super()._build_config(**kwargs)
        # The installed integration does not forward request_options to the SDK.
        # SDK timeouts are milliseconds; avoid automatic retries prolonging requests.
        config.http_options = HttpOptions(
            timeout=20_000, retry_options=HttpRetryOptions(attempts=1)
        )
        return config


@lru_cache(maxsize=1)
def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    """Return the configured Google embedding model (credentials via env)."""
    return GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
