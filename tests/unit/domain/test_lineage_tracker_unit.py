"""Tests for lineage_tracker.py (backend/domain/analytics/lineage_tracker.py).

Data lineage tracking for ETL pipelines with OpenLineage 2026 facets tests.
"""
import pytest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch

from backend.domain.analytics.lineage_tracker import (
    EmbeddingProvenanceFacet,
    PromptVersionFacet,
    ModelVersionFacet,
    ConfidenceScoreFacet,
    LineageEvent,
    LineageTracker,
    OPENLINEAGE_SCHEMA_URL,
    PRODUCER_URL,
    HAS_HTTPX,
)


@pytest.mark.unit
def test_openlineage_constants():
    """Test OpenLineage constants are defined."""
    assert OPENLINEAGE_SCHEMA_URL is not None
    assert PRODUCER_URL is not None
    assert "openlineage" in OPENLINEAGE_SCHEMA_URL.lower()


@pytest.mark.unit
def test_embedding_provenance_facet():
    """Test EmbeddingProvenanceFacet creation and serialization."""
    facet = EmbeddingProvenanceFacet(
        model="text-embedding-004",
        dimensions=768,
        version="2026-01",
        provider="google"
    )
    
    assert facet.model == "text-embedding-004"
    assert facet.dimensions == 768
    
    dict_repr = facet.to_dict()
    assert dict_repr["model"] == "text-embedding-004"
    assert dict_repr["dimensions"] == 768
    assert "_producer" in dict_repr


@pytest.mark.unit
def test_prompt_version_facet():
    """Test PromptVersionFacet creation and serialization."""
    facet = PromptVersionFacet(
        prompt_id="campaign_gen_v1",
        template_hash="abc123",
        version="1.0",
        variables={"city": "Mumbai", "festival": "Diwali"}
    )
    
    assert facet.prompt_id == "campaign_gen_v1"
    assert facet.template_hash == "abc123"
    
    dict_repr = facet.to_dict()
    assert dict_repr["promptId"] == "campaign_gen_v1"
    assert "variables" in dict_repr


@pytest.mark.unit
def test_model_version_facet():
    """Test ModelVersionFacet creation and serialization."""
    facet = ModelVersionFacet(
        model_name="gemini-1.5-pro",
        model_version="2026-01",
        provider="google",
        confidence_score=0.95,
        parameters={"temperature": 0.7}
    )
    
    assert facet.model_name == "gemini-1.5-pro"
    assert facet.confidence_score == 0.95
    
    dict_repr = facet.to_dict()
    assert dict_repr["modelName"] == "gemini-1.5-pro"
    assert dict_repr["confidenceScore"] == 0.95


@pytest.mark.unit
def test_confidence_score_facet():
    """Test ConfidenceScoreFacet creation and serialization."""
    facet = ConfidenceScoreFacet(
        score=0.92,
        threshold=0.70,
        classification="high",
        explanation="Strong semantic match"
    )
    
    assert facet.score == 0.92
    assert facet.classification == "high"
    
    dict_repr = facet.to_dict()
    assert dict_repr["score"] == 0.92
    assert dict_repr["classification"] == "high"


@pytest.mark.unit
def test_lineage_event_creation():
    """Test LineageEvent creation."""
    event = LineageEvent(
        run_id="run_123",
        job_name="test-job",
        inputs={"input1": {"name": "data"}},
        outputs={"output1": {"name": "result"}}
    )
    
    assert event.run_id == "run_123"
    assert event.job_name == "test-job"
    assert event.timestamp is not None


@pytest.mark.unit
def test_lineage_event_to_dict():
    """Test LineageEvent serialization."""
    event = LineageEvent(
        run_id="run_456",
        job_name="embedding-job",
        inputs={"source": {"name": "raw_data"}},
        outputs={"vectors": {"name": "embeddings"}},
        facets={"embedding": MagicMock(to_dict=lambda: {"model": "test"})}
    )
    
    dict_repr = event.to_dict()
    
    assert dict_repr["eventType"] == "COMPLETE"
    assert dict_repr["job"]["name"] == "embedding-job"
    assert "run" in dict_repr
    assert "facets" in dict_repr


@pytest.mark.unit
def test_lineage_tracker_init():
    """Test LineageTracker initialization."""
    tracker = LineageTracker(endpoint="http://test:5000/lineage")
    
    assert tracker.endpoint == "http://test:5000/lineage"
    assert tracker.events == []
    assert tracker._max_events == 10000


@pytest.mark.unit
def test_lineage_tracker_default_endpoint():
    """Test LineageTracker with default endpoint."""
    tracker = LineageTracker()
    
    assert "localhost" in tracker.endpoint


@pytest.mark.unit
def test_generate_run_id():
    """Test run ID generation."""
    tracker = LineageTracker()
    
    run_id1 = tracker._generate_run_id("input1", "input2")
    run_id2 = tracker._generate_run_id("input1", "input2")
    
    assert isinstance(run_id1, str)
    assert len(run_id1) == 32
    assert run_id1 != run_id2  # Should be unique


@pytest.mark.unit
@pytest.mark.asyncio
async def test_track_embedding_generation():
    """Test tracking embedding generation."""
    tracker = LineageTracker()
    
    with patch.object(tracker, '_emit', new_callable=AsyncMock) as mock_emit:
        event = await tracker.track_embedding_generation(
            embedding_model="text-embedding-004",
            dimensions=768,
            source_data="raw_text",
            output_dataset="embeddings_v1",
            version="2026-01",
            provider="google"
        )
        
        assert event is not None
        assert event.job_name == "embedding-generation"
        mock_emit.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_track_prompt_usage():
    """Test tracking prompt usage."""
    tracker = LineageTracker()
    
    with patch.object(tracker, '_emit', new_callable=AsyncMock) as mock_emit:
        event = await tracker.track_prompt_usage(
            prompt_id="campaign_gen",
            prompt_template="Generate campaign for {city} during {festival}",
            variables={"city": "Mumbai", "festival": "Diwali"},
            campaign_id="camp_123",
            model_name="gemini-1.5-pro",
            confidence_score=0.88
        )
        
        assert event is not None
        assert event.job_name == "campaign-generation"
        assert "promptVersion" in event.facets
        mock_emit.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_track_yaml_to_neo4j():
    """Test tracking YAML to Neo4j seeding."""
    tracker = LineageTracker()
    
    with patch.object(tracker, '_emit', new_callable=AsyncMock) as mock_emit:
        event = await tracker.track_yaml_to_neo4j(
            cities_version="v1.2.0",
            festivals_version="v2.0.0",
            records_seeded=15000
        )
        
        assert event is not None
        assert event.job_name == "yaml-to-neo4j-seeding"
        mock_emit.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_track_campaign_generation():
    """Test tracking campaign generation."""
    tracker = LineageTracker()
    
    with patch.object(tracker, '_emit', new_callable=AsyncMock) as mock_emit:
        event = await tracker.track_campaign_generation(
            user_id="user_123",
            campaign_id="camp_456",
            llm_model="gemini-1.5-pro",
            tokens_used=1500
        )
        
        assert event is not None
        assert event.job_name == "campaign-generation"
        mock_emit.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_emit_dedupe():
    """Test event deduplication in emit."""
    tracker = LineageTracker()
    
    event = LineageEvent(
        run_id="run_123",
        job_name="test-job",
        inputs={},
        outputs={}
    )
    
    # First emit should succeed
    await tracker._emit(event)
    
    # Second emit with same key should be skipped
    await tracker._emit(event)
    
    # Should only have one event
    assert len(tracker.events) == 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_emit_max_events_limit():
    """Test max events limit enforcement."""
    tracker = LineageTracker()
    tracker._max_events = 5
    
    # Add 10 events
    for i in range(10):
        event = LineageEvent(
            run_id=f"run_{i}",
            job_name="test-job",
            inputs={},
            outputs={}
        )
        await tracker._emit(event)
    
    # Should only keep 5 most recent
    assert len(tracker.events) == 5


@pytest.mark.unit
@pytest.mark.asyncio
async def test_emit_with_http_client():
    """Test HTTP emission when httpx available."""
    tracker = LineageTracker()
    
    if HAS_HTTPX:
        mock_client = AsyncMock()
        tracker._client = mock_client
        
        event = LineageEvent(
            run_id="run_123",
            job_name="test-job",
            inputs={},
            outputs={}
        )
        
        await tracker._emit(event)
        
        mock_client.post.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_emit_http_error_handling():
    """Test HTTP error handling."""
    tracker = LineageTracker()
    
    if HAS_HTTPX:
        mock_client = AsyncMock()
        mock_client.post.side_effect = Exception("Connection failed")
        tracker._client = mock_client
        
        event = LineageEvent(
            run_id="run_123",
            job_name="test-job",
            inputs={},
            outputs={}
        )
        
        # Should not raise exception
        await tracker._emit(event)
        
        # Event should still be stored locally
        assert len(tracker.events) == 1


@pytest.mark.unit
def test_lineage_event_with_context():
    """Test LineageEvent with context."""
    event = LineageEvent(
        run_id="run_789",
        job_name="job-with-context",
        inputs={},
        outputs={},
        context={"user_id": "user_123", "request_id": "req_456"}
    )
    
    assert event.context["user_id"] == "user_123"
    assert event.context["request_id"] == "req_456"


@pytest.mark.unit
def test_facet_with_defaults():
    """Test facets with default values."""
    facet = ConfidenceScoreFacet(
        score=0.75,
        threshold=0.70,
        classification="medium"
    )
    
    # Should work without optional explanation
    dict_repr = facet.to_dict()
    assert dict_repr["score"] == 0.75
    assert "explanation" in dict_repr
