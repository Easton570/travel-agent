import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

try:
    from dotenv import load_dotenv

    _ROOT = Path(__file__).resolve().parents[1]
    load_dotenv(_ROOT / ".env")
except ImportError:
    pass


class Settings(BaseModel):
    amap_api_key: str = ""
    unsplash_access_key: str = ""


@lru_cache
def get_settings() -> Settings:
    amap_key = (
        os.getenv("AMAP_MAPS_API_KEY")
        or os.getenv("AMAP_API_KEY")
        or ""
    )
    return Settings(
        amap_api_key=amap_key,
        unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", ""),
    )


def require_llm_api_key() -> None:
    if not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY")):
        raise RuntimeError(
            "Missing LLM API key. Set DEEPSEEK_API_KEY or OPENAI_API_KEY in .env or your shell."
        )


def require_amap_api_key() -> None:
    if not get_settings().amap_api_key:
        raise RuntimeError(
            "Missing Amap API key. Set AMAP_MAPS_API_KEY (or AMAP_API_KEY) in .env."
        )
