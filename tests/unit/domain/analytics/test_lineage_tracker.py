"""Risk-based comprehensive tests for Lineage Tracker.

Risk Score: 0.60 (Data lineage for ETL - OpenLineage 2026)
Focus: Facet creation, event tracking, provenance recording
"""

import pytest
import hashlib
from datetime import datetime, UTC
from unittest.mock import patch, MagicMock, AsyncMock
from hypothesis import given, settings, assume
import hypothesis.strategies as st
from apps.backend.infrastructure.analytics.lineage_tracker import (
    LineageTracker,
    LineageEvent,
    EmbeddingProvenanceFacet,
    PromptVersionFacet,
    ModelVersionFacet,
)


# ============================================================================
# A. EMBEDDING PROVENANCE FACET (CRITICAL)
# ============================================================================

class TestEmbeddingProvenanceFacet:
    """CRITICAL: Must track embedding model provenance correctly."""

    def test_creates_facet_with_required_fields(self):
        """
        BEHAVIOR_ID: LINEAGE_001
        BEHAVIOR: Must create facet with model, dimensions, version, provider.
        """
        facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google",
        )
        
        assert facet.model == "text-embedding-004"
        assert facet.dimensions == 768
        assert facet.version == "2026-01"
        assert facet.provider == "google"

    def test_to_dict_includes_schema_url(self):
        """
        BEHAVIOR_ID: LINEAGE_002
        BEHAVIOR: to_dict must include OpenLineage schema URL.
        """
        facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google",
        )
        
        data = facet.to_dict()
        
        assert "_schemaURL" in data
        assert "text-embedding-004" in str(data.values())

    def test_to_dict_includes_producer(self):
        """
        BEHAVIOR_ID: LINEAGE_003
        BEHAVIOR: to_dict must include producer URL.
        """
        facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google",
        )
        
        data = facet.to_dict()
        
        assert "_producer" in data
        assert "bharatmarket-ai" in data["_producer"]


# ============================================================================
# B. PROMPT VERSION FACET (CRITICAL)
# ============================================================================

class TestPromptVersionFacet:
    """CRITICAL: Must track prompt template versioning."""

    def test_creates_facet_with_hash_and_version(self):
        """
        BEHAVIOR_ID: LINEAGE_004
        BEHAVIOR: Must track prompt hash and version.
        """
        template = "Generate campaign for {city} during {festival}"
        template_hash = hashlib.sha256(template.encode()).hexdigest()[:16]
        
        facet = PromptVersionFacet(
            prompt_id="campaign_gen_v2",
            template_hash=template_hash,
            version="2.1.0",
            variables={"city": "mumbai", "festival": "diwali"},
        )
        
        assert facet.prompt_id == "campaign_gen_v2"
        assert facet.template_hash == template_hash
        assert facet.version == "2.1.0"
        assert facet.variables == {"city": "mumbai", "festival": "diwali"}


# ============================================================================
# C. MODEL VERSION FACET (CRITICAL)
# ============================================================================

class TestModelVersionFacet:
    """CRITICAL: Must track LLM model versions."""

    def test_creates_facet_with_model_info(self):
        """
        BEHAVIOR_ID: LINEAGE_005
        BEHAVIOR: Must track model name, version, provider.
        """
        facet = ModelVersionFacet(
            model_name="gemini-2.5-pro",
            model_version="001",
            provider="google",
            confidence_score=0.95,
            parameters={"temperature": 0.7},
        )
        
        assert facet.model_name == "gemini-2.5-pro"
        assert facet.model_version == "001"
        assert facet.provider == "google"
        assert facet.confidence_score == 0.95
        assert facet.parameters == {"temperature": 0.7}


# ============================================================================
# D. LINEAGE EVENT CREATION
# ============================================================================

class TestLineageEventCreation:
    """HIGH: Must create valid lineage events."""

    def test_creates_event_with_run_id(self):
        """
        BEHAVIOR_ID: LINEAGE_006
        BEHAVIOR: Event must have unique run ID.
        """
        event = LineageEvent(
            run_id="run_123",
            job_name="campaign_generation",
            inputs={},
            outputs={},
            event_type="START"
        )
        
        assert event.run_id == "run_123"
        assert event.event_type == "START"
        assert event.job_name == "campaign_generation"

    def test_creates_event_with_timestamp(self):
        """
        BEHAVIOR_ID: LINEAGE_007
        BEHAVIOR: Event must have timestamp.
        """
        before = datetime.now(UTC)
        event = LineageEvent(
            run_id="run_test",
            job_name="test",
            inputs={},
            outputs={},
        )
        after = datetime.now(UTC)
        
        assert before <= event.timestamp <= after

    def test_accepts_facets(self):
        """
        BEHAVIOR_ID: LINEAGE_008
        BEHAVIOR: Event must accept facets.
        """
        embedding_facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google",
        )
        
        event = LineageEvent(
            run_id="run_123",
            job_name="embedding_generation",
            inputs={},
            outputs={},
            facets={"embedding": embedding_facet},
        )
        
        assert "embedding" in event.facets


# ============================================================================
# E. LINEAGE TRACKER
# ============================================================================

class TestLineageTracker:
    """HIGH: Must track and emit lineage events."""

    def test_initializes_with_endpoint(self):
        """
        BEHAVIOR_ID: LINEAGE_009
        BEHAVIOR: Must initialize with optional endpoint.
        """
        tracker = LineageTracker(endpoint="http://localhost:5000")
        
        assert tracker.endpoint == "http://localhost:5000"

    @pytest.mark.asyncio
    async def test_tracks_embedding_provenance(self):
        """
        BEHAVIOR_ID: LINEAGE_010
        BEHAVIOR: Must track embedding model provenance.
        """
        tracker = LineageTracker()
        
        with patch.object(tracker, "_emit", new_callable=AsyncMock) as mock_emit:
            await tracker.track_embedding_generation(
                embedding_model="text-embedding-004",
                dimensions=768,
                source_data="raw",
                output_dataset="vectors",
                run_id="run_123",
            )
            
            mock_emit.assert_called_once()
            event = mock_emit.call_args[0][0]
            assert event.run_id == "run_123"
            assert "embeddingProvenance" in event.facets

    @pytest.mark.asyncio
    async def test_tracks_prompt_version(self):
        """
        BEHAVIOR_ID: LINEAGE_011
        BEHAVIOR: Must track prompt version.
        """
        tracker = LineageTracker()
        
        with patch.object(tracker, "_emit", new_callable=AsyncMock) as mock_emit:
            await tracker.track_prompt_usage(
                prompt_id="campaign_gen",
                prompt_template="Generate for {city}",
                variables={"city": "mumbai"},
                campaign_id="run_123",
                model_name="gemini-2.5-pro",
            )
            
            mock_emit.assert_called_once()
            event = mock_emit.call_args[0][0]
            assert "promptVersion" in event.facets

    @pytest.mark.asyncio
    async def test_tracks_model_version(self):
        """
        BEHAVIOR_ID: LINEAGE_012
        BEHAVIOR: Must track LLM model version.
        """
        tracker = LineageTracker()
        
        with patch.object(tracker, "_emit", new_callable=AsyncMock) as mock_emit:
            await tracker.track_campaign_generation(
                user_id="user_123",
                campaign_id="run_123",
                llm_model="gemini-2.5-pro",
                tokens_used=1000,
            )
            
            mock_emit.assert_called_once()


# ============================================================================
# F. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_facet_to_dict_returns_dict(self):
        """
        BEHAVIOR_ID: LINEAGE_013
        BEHAVIOR: Facet to_dict must return dict.
        """
        facet = EmbeddingProvenanceFacet(
            model="test",
            dimensions=768,
            version="1.0",
            provider="test",
        )
        
        result = facet.to_dict()
        
        assert isinstance(result, dict)

    def test_lineage_event_has_required_fields(self):
        """
        BEHAVIOR_ID: LINEAGE_014
        BEHAVIOR: LineageEvent must have required fields.
        """
        event = LineageEvent(run_id="run_123", job_name="test", inputs={}, outputs={})
        
        assert hasattr(event, "job_name")
        assert hasattr(event, "run_id")
        assert hasattr(event, "timestamp")
