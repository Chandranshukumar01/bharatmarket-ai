from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class VectorDocument:
    id: str
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    distance: Optional[float] = None


class VectorStore(Protocol):
    """Abstract interface for Vector Store operations."""

    def add_documents(self, documents: List[VectorDocument]) -> int:
        """Add documents to the store. Returns count of added docs."""
        ...

    def query(
        self,
        query_text: str,
        n_results: int = 3,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[VectorDocument]:
        """Query for similar documents."""
        ...

    def persist(self) -> None:
        """Force save to disk (if applicable)."""
        ...
