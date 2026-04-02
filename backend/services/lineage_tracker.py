"""Data lineage tracking for ETL pipelines with OpenLineage 2026 facets.

Implements embedding provenance, prompt versioning, and model tracking
for AI/ML pipelines according to OpenLineage 2026 standards.
"""

from typing import Dict, Any, Optional, List
from datetime import datetime
from dataclasses import dataclass, field
import hashlib
import json
import logging
import secrets
import threading
try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False
import anyio

logger = logging.getLogger(__name__)


# OpenLineage 2026 Schema Version
OPENLINEAGE_SCHEMA_URL = "https://openlineage.io/spec/2-0-0/OpenLineage.json"
PRODUCER_URL = "https://github.com/bharatmarket-ai"


@dataclass
class EmbeddingProvenanceFacet:
    """Facet for embedding model provenance (2026).
    
    Tracks vector embedding source model, dimensions, and version.
    """
    model: str  # e.g., "text-embedding-004"
    dimensions: int  # e.g., 768
    version: str  # e.g., "2026-01"
    provider: str  # e.g., "google", "openai"
    
    def to_dict(self) -> Dict:
        return {
            "_producer": PRODUCER_URL,
            "_schemaURL": f"{OPENLINEAGE_SCHEMA_URL}#/definitions/EmbeddingProvenanceFacet",
            "model": self.model,
            "dimensions": self.dimensions,
            "version": self.version,
            "provider": self.provider,
        }


@dataclass
class PromptVersionFacet:
    """Facet for prompt template versioning (2026).
    
    Tracks prompt_id, template hash, and version for reproducibility.
    """
    prompt_id: str
    template_hash: str
    version: str
    variables: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "_producer": PRODUCER_URL,
            "_schemaURL": f"{OPENLINEAGE_SCHEMA_URL}#/definitions/PromptVersionFacet",
            "promptId": self.prompt_id,
            "templateHash": self.template_hash,
            "version": self.version,
            "variables": self.variables,
        }


@dataclass
class ModelVersionFacet:
    """Facet for LLM model version tracking (2026).
    
    Tracks model name, version, provider, and confidence score.
    """
    model_name: str
    model_version: str
    provider: str
    confidence_score: float = 0.0
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "_producer": PRODUCER_URL,
            "_schemaURL": f"{OPENLINEAGE_SCHEMA_URL}#/definitions/ModelVersionFacet",
            "modelName": self.model_name,
            "modelVersion": self.model_version,
            "provider": self.provider,
            "confidenceScore": self.confidence_score,
            "parameters": self.parameters,
        }


@dataclass 
class ConfidenceScoreFacet:
    """Facet for output confidence metrics (2026).
    
    Tracks confidence score, threshold, and classification.
    """
    score: float
    threshold: float
    classification: str  # "high", "medium", "low", "critical"
    explanation: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "_producer": PRODUCER_URL,
            "_schemaURL": f"{OPENLINEAGE_SCHEMA_URL}#/definitions/ConfidenceScoreFacet",
            "score": self.score,
            "threshold": self.threshold,
            "classification": self.classification,
            "explanation": self.explanation,
        }


class LineageEvent:
    """Represents a data lineage event with OpenLineage 2026 facets."""
    
    def __init__(
        self,
        run_id: str,
        job_name: str,
        inputs: Dict[str, Any],
        outputs: Dict[str, Any],
        context: Optional[Dict] = None,
        facets: Optional[Dict[str, Any]] = None  # 2026: Custom facets
    ):
        self.run_id = run_id
        self.job_name = job_name
        self.inputs = inputs
        self.outputs = outputs
        self.context = context or {}
        self.facets = facets or {}  # OpenLineage 2026 facets
        self.timestamp = datetime.utcnow().isoformat()
    
    def to_dict(self) -> Dict:
        """Convert to OpenLineage 2026 compatible format."""
        event = {
            "eventType": "COMPLETE",
            "eventTime": self.timestamp,
            "run": {
                "runId": self.run_id,
            },
            "job": {
                "namespace": "bharatmarket",
                "name": self.job_name,
            },
            "inputs": self.inputs,
            "outputs": self.outputs,
            "producer": PRODUCER_URL,
            "schemaUrl": OPENLINEAGE_SCHEMA_URL,
        }
        
        # Add 2026 facets if present
        if self.facets:
            event["facets"] = {
                k: v.to_dict() if hasattr(v, 'to_dict') else v
                for k, v in self.facets.items()
            }
        
        return event


class LineageTracker:
    """Track data lineage for ETL operations."""
    
    def __init__(self, endpoint: Optional[str] = None):
        self.endpoint = endpoint or "http://localhost:5000/api/v1/lineage"
        self.events: list = []
        self._events_lock = threading.Lock()
        self._seen_event_keys: set[str] = set()
        self._max_events = 10_000
        # Reuse client for connection pooling (production optimization)
        self._client = httpx.AsyncClient(timeout=5.0) if HAS_HTTPX else None
    
    def _generate_run_id(self, *inputs) -> str:
        """Generate unique run ID from inputs using industrial-grade hashing.
        
        Uses: @industrial-scale, @collision-resistance
        """
        content = ":".join(str(i) for i in inputs)
        # Upgrade to SHA-256 for 2026 industrial requirements
        return hashlib.sha256(
            f"{content}:{datetime.utcnow().isoformat()}:{secrets.token_hex(8)}".encode()
        ).hexdigest()[:32]
    
    async def track_embedding_generation(
        self,
        embedding_model: str,
        dimensions: int,
        source_data: str,
        output_dataset: str,
        version: str = "2026-01",
        provider: str = "google"
    ) -> LineageEvent:
        """Track embedding generation with provenance (2026).
        
        Args:
            embedding_model: Model name (e.g., "text-embedding-004")
            dimensions: Vector dimensions (e.g., 768)
            source_data: Source dataset name
            output_dataset: Output dataset name
            version: Model version
            provider: Model provider
            
        Returns:
            LineageEvent with embedding provenance facet
        """
        embedding_facet = EmbeddingProvenanceFacet(
            model=embedding_model,
            dimensions=dimensions,
            version=version,
            provider=provider
        )
        
        event = LineageEvent(
            run_id=self._generate_run_id(embedding_model, source_data),
            job_name="embedding-generation",
            inputs={
                "source_data": {
                    "namespace": "raw",
                    "name": source_data,
                }
            },
            outputs={
                "embeddings": {
                    "namespace": "vectors",
                    "name": output_dataset,
                    "facets": {
                        "embeddingProvenance": embedding_facet.to_dict()
                    }
                }
            },
            facets={
                "embeddingProvenance": embedding_facet
            }
        )
        
        await self._emit(event)
        return event
    
    async def track_prompt_usage(
        self,
        prompt_id: str,
        prompt_template: str,
        variables: Dict[str, Any],
        campaign_id: str,
        model_name: str,
        confidence_score: float = 0.0
    ) -> LineageEvent:
        """Track prompt template usage with versioning (2026).
        
        Args:
            prompt_id: Unique prompt identifier
            prompt_template: Template text (hashed for versioning)
            variables: Template variables used
            campaign_id: Associated campaign
            model_name: LLM model used
            confidence_score: Output confidence
            
        Returns:
            LineageEvent with prompt version facet
        """
        template_hash = hashlib.sha256(
            prompt_template.encode()
        ).hexdigest()[:32]
        
        prompt_facet = PromptVersionFacet(
            prompt_id=prompt_id,
            template_hash=template_hash,
            version="1.0",  # Increment for template changes
            variables=variables
        )
        
        model_facet = ModelVersionFacet(
            model_name=model_name,
            model_version="2026-01",
            provider="google",
            confidence_score=confidence_score
        )
        
        confidence_facet = ConfidenceScoreFacet(
            score=confidence_score,
            threshold=0.70,
            classification="high" if confidence_score >= 0.90 else "medium"
        )
        
        event = LineageEvent(
            run_id=campaign_id,
            job_name="campaign-generation",
            inputs={
                "prompt_template": {
                    "namespace": "templates",
                    "name": prompt_id,
                    "facets": {
                        "promptVersion": prompt_facet.to_dict()
                    }
                }
            },
            outputs={
                "campaign": {
                    "namespace": "bharatmarket",
                    "name": f"campaign:{campaign_id}",
                    "facets": {
                        "modelVersion": model_facet.to_dict(),
                        "confidenceScore": confidence_facet.to_dict()
                    }
                }
            },
            facets={
                "promptVersion": prompt_facet,
                "modelVersion": model_facet,
                "confidenceScore": confidence_facet
            }
        )
        
        await self._emit(event)
        return event
    
    async def track_yaml_to_neo4j(
        self,
        cities_version: str,
        festivals_version: str,
        records_seeded: int
    ) -> LineageEvent:
        """Track YAML to Neo4j ingestion."""
        event = LineageEvent(
            run_id=self._generate_run_id(cities_version, festivals_version),
            job_name="yaml-to-neo4j-seeding",
            inputs={
                "cities_yaml": {
                    "namespace": "config",
                    "name": "cities.yaml",
                    "facets": {"version": cities_version}
                },
                "festivals_yaml": {
                    "namespace": "config", 
                    "name": "festivals.yaml",
                    "facets": {"version": festivals_version}
                }
            },
            outputs={
                "neo4j_graph": {
                    "namespace": "neo4j",
                    "name": "festival-graph",
                    "facets": {
                        "records_seeded": records_seeded,
                        "database": "neo4j"
                    }
                }
            }
        )
        await self._emit(event)
        return event
    
    async def track_campaign_generation(
        self,
        user_id: str,
        campaign_id: str,
        llm_model: str,
        tokens_used: int
    ) -> LineageEvent:
        """Track campaign generation flow."""
        event = LineageEvent(
            run_id=campaign_id,
            job_name="campaign-generation",
            inputs={
                "user_request": {
                    "namespace": "api",
                    "name": "campaign-request",
                    "facets": {"user_id": user_id}
                },
                "llm_model": {
                    "namespace": "gemini",
                    "name": llm_model
                }
            },
            outputs={
                "campaign": {
                    "namespace": "bharatmarket",
                    "name": f"campaign:{campaign_id}",
                    "facets": {
                        "tokens_used": tokens_used,
                        "status": "generated"
                    }
                }
            }
        )
        await self._emit(event)
        return event
    
    async def _emit(self, event: LineageEvent):
        """Emit lineage event to endpoint and store locally."""
        payload = event.to_dict()
        event_key = f"{payload.get('eventType','')}:{event.job_name}:{event.run_id}"

        # Store locally with lock + dedupe to reduce duplicate lineage node races.
        with self._events_lock:
            if event_key in self._seen_event_keys:
                logger.debug("Skipping duplicate lineage event key=%s", event_key)
                return
            self._seen_event_keys.add(event_key)
            self.events.append(payload)
            if len(self.events) > self._max_events:
                overflow = len(self.events) - self._max_events
                dropped = self.events[:overflow]
                self.events = self.events[overflow:]
                for item in dropped:
                    dropped_key = (
                        f"{item.get('eventType','')}:"
                        f"{item.get('job', {}).get('name', '')}:"
                        f"{item.get('run', {}).get('runId', '')}"
                    )
                    self._seen_event_keys.discard(dropped_key)
        
        # Try to send to OpenLineage endpoint (reused client for connection pooling)
        if self._client:
            try:
                await self._client.post(
                    self.endpoint,
                    json=payload,
                    headers={"Content-Type": "application/json"}
                )
            except Exception as e:
                logger.debug(f"Failed to emit lineage event to endpoint: {e}")
        else:
            # Fallback: skip HTTP emission if httpx not available
            logger.debug("httpx not available, skipping lineage HTTP emission")
        
        # Log the event
        logger.info(f"Lineage: {event.job_name} ({event.run_id})")


# Global tracker instance - DISABLED to prevent blocking
# tracker = LineageTracker()
tracker = None  # Disabled: was causing blocking sync HTTP calls
