"""Comprehensive tests for lineage_tracker.py - Phase 4 coverage uplift.

Targets: lineage_tracker.py (441 lines, 0% coverage -> 80%+ target)
"""

import pytest
import hashlib
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.lineage_tracker import (
    OPENLINEAGE_SCHEMA_URL,
    PRODUCER_URL,
    EmbeddingProvenanceFacet,
    PromptVersionFacet,
    ModelVersionFacet,
    ConfidenceScoreFacet,
    LineageEvent,
    LineageTracker,
    tracker,
)


# ============================================================================
# Facet Tests
# ============================================================================

class TestEmbeddingProvenanceFacet:
    """Tests for EmbeddingProvenanceFacet dataclass."""

    def test_facet_creation(self):
        """Test facet creation."""
        facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google"
        )
        assert facet.model == "text-embedding-004"
        assert facet.dimensions == 768
        assert facet.version == "2026-01"
        assert facet.provider == "google"

    def test_to_dict(self):
        """Test conversion to dictionary."""
        facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google"
        )
        result = facet.to_dict()
        
        assert result["_producer"] == PRODUCER_URL
        assert result["_schemaURL"] == f"{OPENLINEAGE_SCHEMA_URL}#/definitions/EmbeddingProvenanceFacet"
        assert result["model"] == "text-embedding-004"
        assert result["dimensions"] == 768
        assert result["version"] == "2026-01"
        assert result["provider"] == "google"


class TestPromptVersionFacet:
    """Tests for PromptVersionFacet dataclass."""

    def test_facet_creation(self):
        """Test facet creation."""
        facet = PromptVersionFacet(
            prompt_id="prompt-123",
            template_hash="abc123",
            version="1.0",
            variables={"city": "Mumbai"}
        )
        assert facet.prompt_id == "prompt-123"
        assert facet.template_hash == "abc123"
        assert facet.version == "1.0"
        assert facet.variables == {"city": "Mumbai"}

    def test_default_variables(self):
        """Test default empty variables."""
        facet = PromptVersionFacet(
            prompt_id="prompt-123",
            template_hash="abc123",
            version="1.0"
        )
        assert facet.variables == {}

    def test_to_dict(self):
        """Test conversion to dictionary."""
        facet = PromptVersionFacet(
            prompt_id="prompt-123",
            template_hash="abc123",
            version="1.0",
            variables={"city": "Mumbai"}
        )
        result = facet.to_dict()
        
        assert result["_producer"] == PRODUCER_URL
        assert result["promptId"] == "prompt-123"
        assert result["templateHash"] == "abc123"
        assert result["version"] == "1.0"
        assert result["variables"] == {"city": "Mumbai"}


class TestModelVersionFacet:
    """Tests for ModelVersionFacet dataclass."""

    def test_facet_creation(self):
        """Test facet creation."""
        facet = ModelVersionFacet(
            model_name="gemini-2.5-pro",
            model_version="2026-01",
            provider="google",
            confidence_score=0.95
        )
        assert facet.model_name == "gemini-2.5-pro"
        assert facet.confidence_score == 0.95

    def test_default_parameters(self):
        """Test default empty parameters."""
        facet = ModelVersionFacet(
            model_name="gemini-2.5-pro",
            model_version="2026-01",
            provider="google"
        )
        assert facet.parameters == {}
        assert facet.confidence_score == 0.0

    def test_to_dict(self):
        """Test conversion to dictionary."""
        facet = ModelVersionFacet(
            model_name="gemini-2.5-pro",
            model_version="2026-01",
            provider="google",
            confidence_score=0.95,
            parameters={"temperature": 0.7}
        )
        result = facet.to_dict()
        
        assert result["modelName"] == "gemini-2.5-pro"
        assert result["confidenceScore"] == 0.95
        assert result["parameters"] == {"temperature": 0.7}


class TestConfidenceScoreFacet:
    """Tests for ConfidenceScoreFacet dataclass."""

    def test_facet_creation(self):
        """Test facet creation."""
        facet = ConfidenceScoreFacet(
            score=0.95,
            threshold=0.70,
            classification="high",
            explanation="Strong match"
        )
        assert facet.score == 0.95
        assert facet.classification == "high"
        assert facet.explanation == "Strong match"

    def test_facet_without_explanation(self):
        """Test facet without optional explanation."""
        facet = ConfidenceScoreFacet(
            score=0.85,
            threshold=0.70,
            classification="medium"
        )
        assert facet.explanation is None

    def test_to_dict(self):
        """Test conversion to dictionary."""
        facet = ConfidenceScoreFacet(
            score=0.95,
            threshold=0.70,
            classification="high",
            explanation="Strong match"
        )
        result = facet.to_dict()
        
        assert result["score"] == 0.95
        assert result["threshold"] == 0.70
        assert result["classification"] == "high"
        assert result["explanation"] == "Strong match"


# ============================================================================
# LineageEvent Tests
# ============================================================================

class TestLineageEvent:
    """Tests for LineageEvent class."""

    def test_event_creation(self):
        """Test event creation."""
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={"input1": {"name": "test"}},
            outputs={"output1": {"name": "result"}}
        )
        assert event.run_id == "run-123"
        assert event.job_name == "test-job"
        assert event.inputs == {"input1": {"name": "test"}}
        assert event.outputs == {"output1": {"name": "result"}}
        assert event.timestamp is not None

    def test_event_with_context(self):
        """Test event with context."""
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={},
            outputs={},
            context={"user_id": "user-123"}
        )
        assert event.context == {"user_id": "user-123"}

    def test_event_with_facets(self):
        """Test event with facets."""
        facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google"
        )
        
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={},
            outputs={},
            facets={"embedding": facet}
        )
        assert "embedding" in event.facets

    def test_to_dict_basic(self):
        """Test basic conversion to dictionary."""
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={"input1": {"name": "test"}},
            outputs={"output1": {"name": "result"}}
        )
        result = event.to_dict()
        
        assert result["eventType"] == "COMPLETE"
        assert result["run"]["runId"] == "run-123"
        assert result["job"]["name"] == "test-job"
        assert result["job"]["namespace"] == "bharatmarket"
        assert result["producer"] == PRODUCER_URL
        assert result["schemaUrl"] == OPENLINEAGE_SCHEMA_URL

    def test_to_dict_with_facets(self):
        """Test conversion with facets."""
        facet = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google"
        )
        
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={},
            outputs={},
            facets={"embedding": facet}
        )
        result = event.to_dict()
        
        assert "facets" in result
        assert "embedding" in result["facets"]
        assert result["facets"]["embedding"]["model"] == "text-embedding-004"


# ============================================================================
# LineageTracker Tests
# ============================================================================

class TestLineageTrackerInit:
    """Tests for LineageTracker initialization."""

    def test_default_initialization(self):
        """Test default initialization."""
        tracker = LineageTracker()
        assert tracker.endpoint == "http://localhost:5000/api/v1/lineage"
        assert tracker.events == []
        assert tracker._max_events == 10000

    def test_custom_endpoint(self):
        """Test custom endpoint."""
        tracker = LineageTracker(endpoint="http://custom:8080/lineage")
        assert tracker.endpoint == "http://custom:8080/lineage"

    def test_global_tracker_none(self):
        """Test global tracker is None (disabled)."""
        assert tracker is None


class TestGenerateRunId:
    """Tests for run ID generation."""

    def test_run_id_generation(self):
        """Test run ID generation."""
        lineage_tracker = LineageTracker()
        run_id = lineage_tracker._generate_run_id("input1", "input2")
        
        assert isinstance(run_id, str)
        assert len(run_id) == 32  # SHA-256 truncated to 32 chars

    def test_run_id_uniqueness(self):
        """Test run IDs are unique."""
        lineage_tracker = LineageTracker()
        run_id1 = lineage_tracker._generate_run_id("input")
        run_id2 = lineage_tracker._generate_run_id("input")
        
        assert run_id1 != run_id2  # Different timestamps make them unique


class TestTrackEmbeddingGeneration:
    """Tests for track_embedding_generation method."""

    @pytest.mark.asyncio
    async def test_track_embedding(self):
        """Test tracking embedding generation."""
        lineage_tracker = LineageTracker()
        
        event = await lineage_tracker.track_embedding_generation(
            embedding_model="text-embedding-004",
            dimensions=768,
            source_data="raw-data",
            output_dataset="embeddings-v1",
            version="2026-01",
            provider="google"
        )
        
        assert event.job_name == "embedding-generation"
        assert "source_data" in event.inputs
        assert "embeddings" in event.outputs
        assert "embeddingProvenance" in event.facets
        
        # Verify event was stored
        assert len(lineage_tracker.events) == 1

    @pytest.mark.asyncio
    async def test_track_embedding_default_version(self):
        """Test tracking with default version."""
        lineage_tracker = LineageTracker()
        
        event = await lineage_tracker.track_embedding_generation(
            embedding_model="text-embedding-004",
            dimensions=768,
            source_data="raw-data",
            output_dataset="embeddings-v1"
        )
        
        facet = event.facets["embeddingProvenance"]
        assert facet.version == "2026-01"
        assert facet.provider == "google"


class TestTrackPromptUsage:
    """Tests for track_prompt_usage method."""

    @pytest.mark.asyncio
    async def test_track_prompt(self):
        """Test tracking prompt usage."""
        lineage_tracker = LineageTracker()
        
        event = await lineage_tracker.track_prompt_usage(
            prompt_id="prompt-123",
            prompt_template="Generate campaign for {city}",
            variables={"city": "Mumbai"},
            campaign_id="campaign-456",
            model_name="gemini-2.5-pro",
            confidence_score=0.95
        )
        
        assert event.job_name == "campaign-generation"
        assert event.run_id == "campaign-456"
        assert "promptVersion" in event.facets
        assert "modelVersion" in event.facets
        assert "confidenceScore" in event.facets
        
        # Verify confidence classification
        confidence_facet = event.facets["confidenceScore"]
        assert confidence_facet.classification == "high"

    @pytest.mark.asyncio
    async def test_track_prompt_medium_confidence(self):
        """Test tracking with medium confidence."""
        lineage_tracker = LineageTracker()
        
        event = await lineage_tracker.track_prompt_usage(
            prompt_id="prompt-123",
            prompt_template="Generate campaign for {city}",
            variables={"city": "Mumbai"},
            campaign_id="campaign-456",
            model_name="gemini-2.5-pro",
            confidence_score=0.80  # Below 0.90 threshold
        )
        
        confidence_facet = event.facets["confidenceScore"]
        assert confidence_facet.classification == "medium"


class TestTrackYamlToNeo4j:
    """Tests for track_yaml_to_neo4j method."""

    @pytest.mark.asyncio
    async def test_track_yaml_ingestion(self):
        """Test tracking YAML to Neo4j ingestion."""
        lineage_tracker = LineageTracker()
        
        event = await lineage_tracker.track_yaml_to_neo4j(
            cities_version="v1.2",
            festivals_version="v2.0",
            records_seeded=150
        )
        
        assert event.job_name == "yaml-to-neo4j-seeding"
        assert "cities_yaml" in event.inputs
        assert "festivals_yaml" in event.inputs
        assert "neo4j_graph" in event.outputs
        
        # Check output facets
        output_facets = event.outputs["neo4j_graph"]["facets"]
        assert output_facets["records_seeded"] == 150


class TestTrackCampaignGeneration:
    """Tests for track_campaign_generation method."""

    @pytest.mark.asyncio
    async def test_track_campaign(self):
        """Test tracking campaign generation."""
        lineage_tracker = LineageTracker()
        
        event = await lineage_tracker.track_campaign_generation(
            user_id="user-123",
            campaign_id="campaign-456",
            llm_model="gemini-2.5-pro",
            tokens_used=1500
        )
        
        assert event.job_name == "campaign-generation"
        assert event.run_id == "campaign-456"
        assert "user_request" in event.inputs
        assert "llm_model" in event.inputs
        assert "campaign" in event.outputs
        
        # Check output facets
        output_facets = event.outputs["campaign"]["facets"]
        assert output_facets["tokens_used"] == 1500
        assert output_facets["status"] == "generated"


# ============================================================================
# Emit and Storage Tests
# ============================================================================

class TestEmit:
    """Tests for _emit method."""

    @pytest.mark.asyncio
    async def test_emit_stores_event(self):
        """Test that emit stores event locally."""
        lineage_tracker = LineageTracker()
        
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={},
            outputs={}
        )
        
        await lineage_tracker._emit(event)
        
        assert len(lineage_tracker.events) == 1
        assert lineage_tracker.events[0]["job"]["name"] == "test-job"

    @pytest.mark.asyncio
    async def test_emit_dedupe(self):
        """Test that duplicate events are deduplicated."""
        lineage_tracker = LineageTracker()
        
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={},
            outputs={}
        )
        
        # Emit same event twice
        await lineage_tracker._emit(event)
        await lineage_tracker._emit(event)
        
        # Should only have one event (dedupe)
        assert len(lineage_tracker.events) == 1

    @pytest.mark.asyncio
    async def test_emit_max_events(self):
        """Test max events limit."""
        lineage_tracker = LineageTracker()
        lineage_tracker._max_events = 3
        
        # Add more events than limit
        for i in range(5):
            event = LineageEvent(
                run_id=f"run-{i}",
                job_name="test-job",
                inputs={},
                outputs={}
            )
            await lineage_tracker._emit(event)
        
        # Should only keep last 3
        assert len(lineage_tracker.events) == 3


# ============================================================================
# HTTP Client Tests
# ============================================================================

class TestHttpClient:
    """Tests for HTTP client functionality."""

    @pytest.mark.asyncio
    async def test_http_client_post(self, monkeypatch):
        """Test HTTP client post."""
        lineage_tracker = LineageTracker()
        
        # Mock the httpx client
        mock_response = MagicMock()
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        lineage_tracker._client = mock_client
        
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={},
            outputs={}
        )
        
        await lineage_tracker._emit(event)
        
        # Verify HTTP POST was called
        mock_client.post.assert_called_once()

    @pytest.mark.asyncio
    async def test_http_client_exception(self, monkeypatch):
        """Test HTTP client exception handling."""
        lineage_tracker = LineageTracker()
        
        # Mock client that raises exception
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=Exception("Connection error"))
        lineage_tracker._client = mock_client
        
        event = LineageEvent(
            run_id="run-123",
            job_name="test-job",
            inputs={},
            outputs={}
        )
        
        # Should not raise - should log and continue
        await lineage_tracker._emit(event)
        
        # Event should still be stored locally
        assert len(lineage_tracker.events) == 1


# ============================================================================
# Integration Tests
# ============================================================================

class TestLineageIntegration:
    """Integration tests for LineageTracker."""

    @pytest.mark.asyncio
    async def test_full_lineage_workflow(self):
        """Test full lineage tracking workflow."""
        lineage_tracker = LineageTracker()
        
        # Track embedding generation
        embedding_event = await lineage_tracker.track_embedding_generation(
            embedding_model="text-embedding-004",
            dimensions=768,
            source_data="raw-campaigns",
            output_dataset="campaign-embeddings"
        )
        
        # Track prompt usage (different campaign ID to avoid dedupe)
        prompt_event = await lineage_tracker.track_prompt_usage(
            prompt_id="campaign-generator",
            prompt_template="Generate campaign for {city} during {festival}",
            variables={"city": "Mumbai", "festival": "Diwali"},
            campaign_id="campaign-123",
            model_name="gemini-2.5-pro",
            confidence_score=0.92
        )
        
        # Track campaign generation (different campaign ID to avoid dedupe with prompt event)
        campaign_event = await lineage_tracker.track_campaign_generation(
            user_id="user-456",
            campaign_id="campaign-456",  # Different ID from prompt event
            llm_model="gemini-2.5-pro",
            tokens_used=2000
        )
        
        # Verify all events stored (3 unique events)
        assert len(lineage_tracker.events) == 3
        
        # Verify event contents
        event_dicts = lineage_tracker.events
        job_names = [e["job"]["name"] for e in event_dicts]
        assert "embedding-generation" in job_names
        assert "campaign-generation" in job_names

    def test_facet_serialization(self):
        """Test that all facet types serialize correctly."""
        embedding = EmbeddingProvenanceFacet(
            model="text-embedding-004",
            dimensions=768,
            version="2026-01",
            provider="google"
        )
        
        prompt = PromptVersionFacet(
            prompt_id="test-prompt",
            template_hash="abc123",
            version="1.0"
        )
        
        model = ModelVersionFacet(
            model_name="gemini-2.5-pro",
            model_version="2026-01",
            provider="google"
        )
        
        confidence = ConfidenceScoreFacet(
            score=0.95,
            threshold=0.70,
            classification="high"
        )
        
        # All should have to_dict method
        assert hasattr(embedding, 'to_dict')
        assert hasattr(prompt, 'to_dict')
        assert hasattr(model, 'to_dict')
        assert hasattr(confidence, 'to_dict')
        
        # All should return dictionaries
        assert isinstance(embedding.to_dict(), dict)
        assert isinstance(prompt.to_dict(), dict)
        assert isinstance(model.to_dict(), dict)
        assert isinstance(confidence.to_dict(), dict)
