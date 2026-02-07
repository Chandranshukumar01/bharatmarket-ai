from typing import Any, Dict, Iterable, List, Optional
import logging
from backend.services.vector_store.factory import get_vector_store
from backend.services.vector_store.base import VectorDocument

logger = logging.getLogger(__name__)

def index_campaign_examples(examples: Iterable[Dict[str, Any]]) -> int:
    store = get_vector_store()
    
    # Transform dicts to VectorDocuments
    docs = []
    for ex in examples:
        text = ex.get("text") or ex.get("content") or ""
        if not text:
            continue
            
        doc = VectorDocument(
            id=str(ex.get("id", "")),
            text=text,
            metadata=ex.get("metadata", {})
        )
        docs.append(doc)
        
    return store.add_documents(docs)

def query_similar_campaigns(
    *,
    query_text: str,
    filters: Optional[Dict[str, Any]] = None,
    n_results: int = 3,
) -> List[Dict[str, Any]]:
    store = get_vector_store()
    
    results = store.query(query_text, n_results, filters)
    
    # Transform back to dicts expected by consumers
    output = []
    for doc in results:
        output.append({
            "text": doc.text,
            "metadata": doc.metadata,
            "distance": doc.distance
        })
    return output
