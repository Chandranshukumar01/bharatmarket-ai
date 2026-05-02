from __future__ import annotations

import hashlib
from typing import Any, Dict, List

from backend.core.clients import get_neo4j_driver
from backend.core.config.settings import get_settings


def _hash_embedding(text: str, dim: int) -> List[float]:
    digest = hashlib.sha256((text or "").encode("utf-8")).digest()
    values = [b / 255.0 for b in digest]
    if dim <= len(values):
        return values[:dim]
    repeats = (dim // len(values)) + 1
    return (values * repeats)[:dim]


def build_query_embedding(text: str) -> List[float]:
    settings = get_settings()
    return _hash_embedding(text, settings.neo4j_vector_dimensions)


def query_festival_embeddings(
    *, query_text: str, top_k: int = 3
) -> List[Dict[str, Any]]:
    driver = get_neo4j_driver()
    if not driver:
        return []

    settings = get_settings()
    embedding = build_query_embedding(query_text)
    query = (
        "CALL db.index.vector.queryNodes($index_name, $k, $embedding) "
        "YIELD node, score "
        "RETURN node, score"
    )

    try:
        with driver.session() as session:
            result = session.run(
                query,
                index_name=settings.neo4j_vector_index,
                k=top_k,
                embedding=embedding,
            )
            output = []
            for record in result:
                node = record.get("node")
                if hasattr(node, "get"):
                    name = node.get("name")
                elif isinstance(node, dict):
                    name = node.get("name")
                else:
                    name = None
                output.append(
                    {"node": node, "score": record.get("score"), "name": name}
                )
            return output
    except Exception:
        return []
