from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def load_cities() -> Dict[str, Any]:
    path = _repo_root() / "config" / "cities.yaml"
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("cities", {})


@lru_cache(maxsize=1)
def load_festivals() -> Dict[str, Any]:
    path = _repo_root() / "config" / "festivals.yaml"
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("festivals", {})
