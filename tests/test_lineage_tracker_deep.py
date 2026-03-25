"""Deep behavioral tests for Lineage Tracker - OpenLineage 2026 Compliance.

Batch 5: 2026 Infrastructure & Lineage
- OpenLineage 2026 embedding provenance facets
- Prompt versioning and traceability
- Model version tracking with confidence scores
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock
from backend.services.lineage_tracker import (
    LineageTracker,
    LineageEvent,
    EmbeddingProvenanceFacet,
    PromptVersionFacet,
    ModelVersionFacet,
    ConfidenceScoreFacet,
    OPENLINEAGE_SCHEMA_URL,
    PRODUCER_URL,
)


# =============================================================================
# Test 1: OpenLineage Schema URL
# =============================================================================

def test_openlineage_schema_url_2026():
    """
    Verify OpenLineage schema URL points to 2026 version (2-0-0).
    """
    # Assert
    assert OPENLINEAGE_SCHEMA_URL == "https://openlineage.io/spec/2-0-0/OpenLineage.json"
    assert "2-0-0" in OPENLINEAGE_SCHEMA_URL


# =============================================================================
# Test 2: Producer URL
# =============================================================================

def test_producer_url():
    """
    Verify producer URL is set correctly.
    """
    # Assert
    assert PRODUCER_URL == "https://github.com/bharatmarket-ai"


# =============================================================================
# Test 3: Embedding Provenance Facet Creation
# =============================================================================

def test_embedding_provenance_facet_creation():
    """
    Verify EmbeddingProvenanceFacet dataclass creation.
    """
    # Arrange & Act
    facet = EmbeddingProvenanceFacet(
        model="text-embedding-004",
        dimensions=768,
        version="2026-01",
        provider="google"
    )
    
    # Assert
    assert facet.model == "text-embedding-004"
    assert facet.dimensions == 768
    assert facet.version == "2026-01"
    assert facet.provider == "google"


# =============================================================================
# Test 4: Embedding Provenance Facet to_dict
# =============================================================================

def test_embedding_provenance_facet_to_dict():
    """
    Verify EmbeddingProvenanceFacet serialization.
    """
    # Arrange
    facet = EmbeddingProvenanceFacet(
        model="text-embedding-004",
        dimensions=768,
        version="2026-01",
        provider="google"
    )
    
    # Act
    data = facet.to_dict()
    
    # Assert
    assert data["_producer"] == PRODUCER_URL
    assert "EmbeddingProvenanceFacet" in data["_schemaURL"]
    assert data["model"] == "text-embedding-004"
    assert data["dimensions"] == 768
    assert data["version"] == "2026-01"
    assert data["provider"] == "google"


# =============================================================================
# Test 5: Prompt Version Facet Creation
# =============================================================================

def test_prompt_version_facet_creation():
    """
    Verify PromptVersionFacet dataclass creation.
    """
    # Arrange & Act
    facet = PromptVersionFacet(
        prompt_id="campaign-generation-v2",
        template_hash="a1b2c3d4e5f6",
        version="2.1.0",
        variables={"festival": "Diwali", "city": "Jaipur"}
    )
    
    # Assert
    assert facet.prompt_id == "campaign-generation-v2"
    assert facet.template_hash == "a1b2c3d4e5f6"
    assert facet.version == "2.1.0"
    assert facet.variables == {"festival": "Diwali", "city": "Jaipur"}


# =============================================================================
# Test 6: Prompt Version Facet to_dict
# =============================================================================

def test_prompt_version_facet_to_dict():
    """
    Verify PromptVersionFacet serialization with camelCase keys.
    """
    # Arrange
    facet = PromptVersionFacet(
        prompt_id="campaign-generation-v2",
        template_hash="a1b2c3d4e5f6",
        version="2.1.0"
    )
    
    # Act
    data = facet.to_dict()
    
    # Assert
    assert data["_producer"] == PRODUCER_URL
    assert "PromptVersionFacet" in data["_schemaURL"]
    assert data["promptId"] == "campaign-generation-v2"  # camelCase
    assert data["templateHash"] == "a1b2c3d4e5f6"  # camelCase
    assert data["version"] == "2.1.0"
    assert data["variables"] == {}


# =============================================================================
# Test 7: Model Version Facet Creation
# =============================================================================

def test_model_version_facet_creation():
    """
    Verify ModelVersionFacet dataclass creation.
    """
    # Arrange & Act
    facet = ModelVersionFacet(
        model_name="gemini-2.5-pro",
        model_version="2026-01",
        provider="google",
        confidence_score=0.95,
        parameters={"temperature": 0.7}
    )
    
    # Assert
    assert facet.model_name == "gemini-2.5-pro"
    assert facet.model_version == "2026-01"
    assert facet.provider == "google"
    assert facet.confidence_score == 0.95
    assert facet.parameters == {"temperature": 0.7}


# =============================================================================
# Test 8: Model Version Facet to_dict
# =============================================================================

def test_model_version_facet_to_dict():
    """
    Verify ModelVersionFacet serialization with camelCase keys.
    """
    # Arrange
    facet = ModelVersionFacet(
        model_name="gemini-2.5-pro",
        model_version="2026-01",
        provider="google",
        confidence_score=0.95
    )
    
    # Act
    data = facet.to_dict()
    
    # Assert
    assert data["_producer"] == PRODUCER_URL
    assert "ModelVersionFacet" in data["_schemaURL"]
    assert data["modelName"] == "gemini-2.5-pro"  # camelCase
    assert data["modelVersion"] == "2026-01"  # camelCase
    assert data["provider"] == "google"
    assert data["confidenceScore"] == 0.95  # camelCase


# =============================================================================
# Test 9: Confidence Score Facet Creation
# =============================================================================

def test_confidence_score_facet_creation():
    """
    Verify ConfidenceScoreFacet dataclass creation.
    """
    # Arrange & Act
    facet = ConfidenceScoreFacet(
        score=0.92,
        threshold=0.70,
        classification="high",
        explanation="High confidence due to clear input"
    )
    
    # Assert
    assert facet.score == 0.92
    assert facet.threshold == 0.70
    assert facet.classification == "high"
    assert facet.explanation == "High confidence due to clear input"


# =============================================================================
# Test 10: Confidence Score Facet to_dict
# =============================================================================

def test_confidence_score_facet_to_dict():
    """
    Verify ConfidenceScoreFacet serialization.
    """
    # Arrange
    facet = ConfidenceScoreFacet(
        score=0.85,
        threshold=0.70,
        classification="medium"
    )
    
    # Act
    data = facet.to_dict()
    
    # Assert
    assert data["_producer"] == PRODUCER_URL
    assert "ConfidenceScoreFacet" in data["_schemaURL"]
    assert data["score"] == 0.85
    assert data["threshold"] == 0.70
    assert data["classification"] == "medium"
    assert data["explanation"] is None


# =============================================================================
# Test 11: LineageEvent Creation with Facets
# =============================================================================

def test_lineage_event_creation_with_facets():
    """
    Verify LineageEvent creation with 2026 facets.
    """
    # Arrange
    embedding_facet = EmbeddingProvenanceFacet(
        model="text-embedding-004",
        dimensions=768,
        version="2026-01",
        provider="google"
    )
    
    # Act
    event = LineageEvent(
        run_id="run-123",
        job_name="embedding-generation",
        inputs={"source": "test"},
        outputs={"embeddings": "test"},
        facets={"embeddingProvenance": embedding_facet}
    )
    
    # Assert
    assert event.run_id == "run-123"
    assert event.job_name == "embedding-generation"
    assert event.facets["embeddingProvenance"] == embedding_facet
    assert isinstance(event.timestamp, str)


# =============================================================================
# Test 12: LineageEvent to_dict with Facets
# =============================================================================

def test_lineage_event_to_dict_with_facets():
    """
    Verify LineageEvent serialization includes 2026 facets.
    """
    # Arrange
    embedding_facet = EmbeddingProvenanceFacet(
        model="text-embedding-004",
        dimensions=768,
        version="2026-01",
        provider="google"
    )
    
    event = LineageEvent(
        run_id="run-123",
        job_name="embedding-generation",
        inputs={"source": "test"},
        outputs={"embeddings": "test"},
        facets={"embeddingProvenance": embedding_facet}
    )
    
    # Act
    data = event.to_dict()
    
    # Assert
    assert data["eventType"] == "COMPLETE"
    assert "eventTime" in data
    assert data["run"]["runId"] == "run-123"
    assert data["job"]["namespace"] == "bharatmarket"
    assert data["producer"] == PRODUCER_URL
    assert data["schemaUrl"] == OPENLINEAGE_SCHEMA_URL
    assert "facets" in data
    assert "embeddingProvenance" in data["facets"]
    assert data["facets"]["embeddingProvenance"]["model"] == "text-embedding-004"


# =============================================================================
# Test 13: LineageTracker Track Embedding Generation
# =============================================================================

def test_lineage_tracker_track_embedding_generation():
    """
    Verify track_embedding_generation creates proper event.
    """
    # Arrange
    tracker = LineageTracker()
    
    # Act
    event = tracker.track_embedding_generation(
        embedding_model="text-embedding-004",
        dimensions=768,
        source_data="raw-campaigns",
        output_dataset="campaign-embeddings",
        version="2026-01",
        provider="google"
    )
    
    # Assert
    assert event.job_name == "embedding-generation"
    assert "embeddingProvenance" in event.facets
    assert event.facets["embeddingProvenance"].model == "text-embedding-004"
    assert event.facets["embeddingProvenance"].dimensions == 768
    assert event.inputs["source_data"]["namespace"] == "raw"
    assert event.outputs["embeddings"]["namespace"] == "vectors"


# =============================================================================
# Test 14: LineageTracker Track Prompt Usage
# =============================================================================

def test_lineage_tracker_track_prompt_usage():
    """
    Verify track_prompt_usage creates proper event with all facets.
    """
    # Arrange
    tracker = LineageTracker()
    
    # Act
    event = tracker.track_prompt_usage(
        prompt_id="campaign-generation-v2",
        prompt_template="Generate campaign for {festival} in {city}",
        variables={"festival": "Diwali", "city": "Jaipur"},
        campaign_id="camp-123",
        model_name="gemini-2.5-pro",
        confidence_score=0.92
    )
    
    # Assert
    assert event.job_name == "campaign-generation"
    assert event.run_id == "camp-123"
    assert "promptVersion" in event.facets
    assert "modelVersion" in event.facets
    assert "confidenceScore" in event.facets
    assert event.facets["modelVersion"].model_name == "gemini-2.5-pro"
    assert event.facets["confidenceScore"].score == 0.92
    assert event.facets["confidenceScore"].classification == "high"


# =============================================================================
# Test 15: LineageTracker Track Prompt Usage - Medium Confidence
# =============================================================================

def test_lineage_tracker_track_prompt_usage_medium_confidence():
    """
    Verify track_prompt_usage classifies medium confidence correctly.
    """
    # Arrange
    tracker = LineageTracker()
    
    # Act
    event = tracker.track_prompt_usage(
        prompt_id="campaign-generation-v2",
        prompt_template="Generate campaign...",
        variables={},
        campaign_id="camp-456",
        model_name="gemini-2.5-pro",
        confidence_score=0.85  # Below 0.90 threshold
    )
    
    # Assert
    assert event.facets["confidenceScore"].classification == "medium"


# =============================================================================
# Test 16: LineageEvent without Facets
# =============================================================================

def test_lineage_event_without_facets():
    """
    Verify LineageEvent works without facets (backward compatibility).
    """
    # Arrange & Act
    event = LineageEvent(
        run_id="run-456",
        job_name="simple-job",
        inputs={"input": "test"},
        outputs={"output": "test"}
    )
    
    # Assert
    assert event.facets == {}
    
    data = event.to_dict()
    assert "facets" not in data  # Should not include empty facets


# =============================================================================
# Test 17: Template Hash Generation
# =============================================================================

def test_template_hash_generation():
    """
    Verify template hash is generated consistently.
    """
    # Arrange
    tracker = LineageTracker()
    
    # Act - Same template should generate same hash
    event1 = tracker.track_prompt_usage(
        prompt_id="test",
        prompt_template="Generate {festival} campaign",
        variables={},
        campaign_id="camp-1",
        model_name="gemini"
    )
    
    event2 = tracker.track_prompt_usage(
        prompt_id="test",
        prompt_template="Generate {festival} campaign",
        variables={},
        campaign_id="camp-2",
        model_name="gemini"
    )
    
    # Assert
    hash1 = event1.facets["promptVersion"].template_hash
    hash2 = event2.facets["promptVersion"].template_hash
    assert hash1 == hash2  # Same template = same hash
    assert len(hash1) == 32  # SHA-256 hex truncated to 32 chars


# =============================================================================
# Test 18: Run ID Generation
# =============================================================================

def test_run_id_generation():
    """
    Verify run ID is generated from inputs.
    """
    # Arrange
    tracker = LineageTracker()
    
    # Act
    run_id = tracker._generate_run_id("Diwali", "Jaipur", "2026")
    
    # Assert
    assert isinstance(run_id, str)
    assert len(run_id) == 32  # SHA-256 hex truncated


# =============================================================================
# Test 19: LineageTracker Endpoint Configuration
# =============================================================================

def test_lineage_tracker_endpoint():
    """
    Verify LineageTracker endpoint configuration.
    """
    # Arrange & Act
    tracker = LineageTracker()
    
    # Assert
    assert tracker.endpoint == "http://localhost:5000/api/v1/lineage"
    assert isinstance(tracker.events, list)


# =============================================================================
# Test 21: Track YAML to Neo4j
# =============================================================================

def test_track_yaml_to_neo4j():
    """
    Verify track_yaml_to_neo4j creates correct lineage event (Lines 306-340).
    """
    # Arrange
    tracker = LineageTracker()
    
    # Act
    event = tracker.track_yaml_to_neo4j(
        cities_version="v1.2.0",
        festivals_version="v1.3.0",
        records_seeded=150
    )
    
    # Assert
    assert isinstance(event, LineageEvent)
    assert event.job_name == "yaml-to-neo4j-seeding"
    assert "cities_yaml" in event.inputs
    assert "festivals_yaml" in event.inputs
    assert "neo4j_graph" in event.outputs
    assert event.inputs["cities_yaml"]["facets"]["version"] == "v1.2.0"
    assert event.inputs["festivals_yaml"]["facets"]["version"] == "v1.3.0"
    assert event.outputs["neo4j_graph"]["facets"]["records_seeded"] == 150
    assert event.outputs["neo4j_graph"]["facets"]["database"] == "neo4j"


# =============================================================================
# Test 22: Track Campaign Generation
# =============================================================================

def test_track_campaign_generation():
    """
    Verify track_campaign_generation creates correct lineage event (Lines 342-376).
    """
    # Arrange
    tracker = LineageTracker()
    
    # Act
    event = tracker.track_campaign_generation(
        user_id="user-123",
        campaign_id="campaign-456",
        llm_model="gemini-1.5-pro",
        tokens_used=2500
    )
    
    # Assert
    assert isinstance(event, LineageEvent)
    assert event.job_name == "campaign-generation"
    assert event.run_id == "campaign-456"
    assert "user_request" in event.inputs
    assert "llm_model" in event.inputs
    assert "campaign" in event.outputs
    assert event.inputs["user_request"]["facets"]["user_id"] == "user-123"
    assert event.inputs["llm_model"]["name"] == "gemini-1.5-pro"
    assert event.outputs["campaign"]["facets"]["tokens_used"] == 2500
    assert event.outputs["campaign"]["facets"]["status"] == "generated"


# =============================================================================
# Test 23: Emit Method with Request Failure
# =============================================================================

def test_emit_with_request_failure():
    """
    Verify _emit handles request failure gracefully (Lines 378-396).
    """
    # Arrange
    tracker = LineageTracker()
    event = LineageEvent(
        run_id="test-run",
        job_name="test-job",
        inputs={},
        outputs={}
    )
    
    # Mock requests.post to raise exception
    with patch("backend.services.lineage_tracker.requests.post") as mock_post:
        mock_post.side_effect = Exception("Connection refused")
        
        with patch("backend.services.lineage_tracker.logger") as mock_logger:
            # Act - should not raise
            tracker._emit(event)
            
            # Assert
            assert len(tracker.events) == 1
            mock_logger.debug.assert_called_once()
            mock_logger.info.assert_called_once()


# =============================================================================
# Test 24: Emit Method Success
# =============================================================================

def test_emit_success():
    """
    Verify _emit sends event to endpoint successfully.
    """
    # Arrange
    tracker = LineageTracker()
    event = LineageEvent(
        run_id="test-run",
        job_name="test-job",
        inputs={},
        outputs={}
    )
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    
    with patch("backend.services.lineage_tracker.requests.post", return_value=mock_response) as mock_post:
        with patch("backend.services.lineage_tracker.logger") as mock_logger:
            # Act
            tracker._emit(event)
            
            # Assert
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert call_args[0][0] == tracker.endpoint
            assert "Content-Type" in call_args[1]["headers"]
            assert call_args[1]["timeout"] == 5
            mock_logger.info.assert_called_once()


# =============================================================================
# Test 25: Global Tracker Instance
# =============================================================================

def test_global_tracker_instance():
    """
    Verify global tracker instance exists (Line 400).
    """
    from backend.services.lineage_tracker import tracker
    
    assert isinstance(tracker, LineageTracker)
    assert tracker.endpoint == "http://localhost:5000/api/v1/lineage"
