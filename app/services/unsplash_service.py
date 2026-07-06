import logging
import os
from functools import lru_cache
from typing import Dict, List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

# In-memory cache: same attraction query won't hit Unsplash twice in one process
_photo_cache: dict[str, Optional[str]] = {}


class UnsplashService:
    """Unsplash图片服务 — failures never block trip planning."""

    def __init__(
        self,
        access_key: str,
        timeout: tuple[float, float] = (5.0, 12.0),
        max_retries: int = 1,
    ):
        self.access_key = access_key
        self.base_url = "https://api.unsplash.com"
        self.timeout = timeout
        self._session = self._build_session(max_retries)

    @staticmethod
    def _build_session(max_retries: int) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=max_retries,
            connect=max_retries,
            read=max_retries,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def search_photos(self, query: str, per_page: int = 10) -> List[Dict]:
        """搜索图片"""
        try:
            response = self._session.get(
                f"{self.base_url}/search/photos",
                params={
                    "query": query,
                    "per_page": per_page,
                    "client_id": self.access_key,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()

            results = response.json().get("results", [])
            photos = []
            for result in results:
                urls = result.get("urls") or {}
                user = result.get("user") or {}
                if not urls.get("regular"):
                    continue
                photos.append(
                    {
                        "url": urls["regular"],
                        "description": result.get("description") or "",
                        "photographer": user.get("name") or "",
                    }
                )
            return photos

        except requests.exceptions.SSLError as exc:
            logger.warning("Unsplash SSL error for query %r: %s", query, type(exc).__name__)
            return []
        except requests.exceptions.Timeout:
            logger.warning("Unsplash timeout for query %r", query)
            return []
        except requests.exceptions.RequestException as exc:
            logger.warning("Unsplash request failed for query %r: %s", query, type(exc).__name__)
            return []
        except Exception as exc:
            logger.warning("Unsplash unexpected error for query %r: %s", query, type(exc).__name__)
            return []

    def get_photo_url(self, query: str) -> Optional[str]:
        """获取单张图片URL（带进程内缓存）"""
        if query in _photo_cache:
            return _photo_cache[query]

        photos = self.search_photos(query, per_page=1)
        url = photos[0]["url"] if photos else None
        _photo_cache[query] = url
        return url


def is_unsplash_enabled() -> bool:
    flag = os.getenv("UNSPLASH_ENABLED", "true").lower()
    return flag not in ("0", "false", "no", "off")


@lru_cache
def get_unsplash_service_cached(access_key: str) -> UnsplashService:
    connect_timeout = float(os.getenv("UNSPLASH_CONNECT_TIMEOUT", "5"))
    read_timeout = float(os.getenv("UNSPLASH_READ_TIMEOUT", "12"))
    max_retries = int(os.getenv("UNSPLASH_MAX_RETRIES", "1"))
    return UnsplashService(
        access_key=access_key,
        timeout=(connect_timeout, read_timeout),
        max_retries=max_retries,
    )
