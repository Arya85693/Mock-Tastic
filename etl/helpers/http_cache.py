"""Download helper used by every fetch_*.py script.

fetch() saves each answer to a file under data/raw_downloads/. Asking for the same
thing again reads that file instead of calling the API, which keeps you inside
rate limits and makes the pipeline repeatable.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import requests

from helpers.settings import USER_AGENT


class FetchError(Exception):
    """An HTTP request failed. .status holds the HTTP status code (or None)."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


_session: requests.Session | None = None
_last_call: dict[str, float] = {}


def _get_session() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers["User-Agent"] = USER_AGENT
    return _session


def fetch(
    url: str,
    *,
    params: dict | None = None,
    headers: dict | None = None,
    cache_file: Path | None = None,
    min_interval: float = 0.0,
    as_json: bool = True,
    retries: int = 3,
):
    """GET a URL, using cache_file if it already exists.

    min_interval is the minimum number of seconds between two real requests to the
    same host. It is how the scripts respect each API's rate limit.
    """
    if cache_file is not None and cache_file.exists():
        text = cache_file.read_text(encoding="utf-8")
        return json.loads(text) if as_json else text

    host = url.split("/")[2]
    status = None
    for attempt in range(retries):
        wait = _last_call.get(host, 0.0) + min_interval - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            resp = _get_session().get(url, params=params, headers=headers, timeout=30)
        except requests.RequestException as exc:  # network trouble: retry
            _last_call[host] = time.time()
            if attempt == retries - 1:
                raise FetchError(f"Could not reach {host}: {exc}") from exc
            time.sleep(5 * (attempt + 1))
            continue
        _last_call[host] = time.time()
        status = resp.status_code
        if status == 429 or status >= 500:  # rate limited or server error: back off and retry
            time.sleep(10 * (attempt + 1))
            continue
        if status >= 400:
            raise FetchError(f"{host} answered HTTP {status}: {resp.text[:200]}", status)
        if as_json:
            data = resp.json()
            text = json.dumps(data, ensure_ascii=False, indent=1)
        else:
            data = text = resp.text
        if cache_file is not None:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(text, encoding="utf-8")
        return data
    raise FetchError(f"{host} kept failing (last HTTP status {status})", status)
