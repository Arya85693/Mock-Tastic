"""Small shared helpers: comparing names, formatting titles, dates, and JSON files."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def slug(text: str, limit: int = 80) -> str:
    """Safe file-name version of a string: 'Piña Colada!' -> 'pina-colada'."""
    plain = strip_accents(text).lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:limit] or "blank"


def match_key(name: str) -> str:
    """Key used to decide whether two names are the same drink or ingredient.
    Ignores case, accents, punctuation and a leading 'the'."""
    key = strip_accents(name).lower()
    key = re.sub(r"[^a-z0-9]+", " ", key).strip()
    key = re.sub(r"^the ", "", key)
    return key


SMALL_WORDS = {"a", "an", "and", "de", "del", "di", "du", "la", "le", "of", "on", "or", "the", "with", "y"}


def nice_title(text: str) -> str:
    """'creme de cassis' -> 'Creme de Cassis', "pimm's no. 1" -> "Pimm's No. 1"."""
    words = text.strip().split()
    out = []
    for i, word in enumerate(words):
        if i > 0 and word.lower() in SMALL_WORDS:
            out.append(word.lower())
            continue
        parts = word.split("-")
        out.append("-".join(p[:1].upper() + p[1:] for p in parts))
    return " ".join(out)


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def file_time(path: Path) -> str:
    """When a saved file was written, as a MySQL DATETIME string."""
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
