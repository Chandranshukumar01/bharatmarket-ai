"""Tests for ETL - Lineage Tracker.

Uses: @deep-thinker, @hallucination-validator, @deep-researcher, @data-engineer, @test-runner-validator
"""

import pytest

# Mark all tests in this file as unit tests
pytestmark = pytest.mark.unit

from datetime import datetime
from unittest.mock import patch, MagicMock
import json

from apps.backend.services.lineage_tracker import (
    LineageTracker,
    LineageEvent,
)


class TestLineageEvent:
    """Test suite for LineageEvent."""

    @pytest.fixture
    def sample_event(self):
        """Create a sample lineage event."""
        return LineageEvent(
            run_id="run_001",
            job_name="test-job",
            inputs={"input1": {"name": "source1"}},
            outputs={"output1": {"name": "dest1"}},
            context={"user": "test_user"}
        )

    def test_event_creation(self, sample_event):
        """Test creating a lineage event."""
        # Assert
        assert sample_event.run_id == "run_001"
        assert sample_event.job_name == "test-job"
        assert sample_event.inputs == {"input1": {"name": "source1"}}
        assert sample_event.outputs == {"output1": {"name": "dest1"}}
        assert sample_event.context == {"user": "test_user"}
        assert sample_event.timestamp is not None

    def test_event_to_dict(self, sample_event):
        """Test converting event to OpenLineage format."""
        # Act
        result = sample_event.to_dict()

        # Assert
        assert result["eventType"] == "COMPLETE"
        assert result["eventTime"] == sample_event.timestamp
        assert result["run"]["runId"] == "run_001"
        assert result["job"]["namespace"] == "bharatmarket"
        assert result["job"]["name"] == "test-job"
        assert result["inputs"] == {"input1": {"name": "source1"}}
        assert result["outputs"] == {"output1": {"name": "dest1"}}
        assert result["producer"] == "https://github.com/bharatmarket-ai"
        assert "schemaUrl" in result

    def test_event_default_context(self):
        """Test event with default empty context."""
        # Arrange & Act
        event = LineageEvent(
            run_id="run_002",
            job_name="test-job-2",
            inputs={},
            outputs={}
        )

        # Assert
        assert event.context == {}


class TestLineageTracker:
    """Test suite for LineageTracker."""

    @pytest.fixture
    def tracker(self):
        """Create fresh tracker for each test."""
        return LineageTracker(endpoint="http://test:5000/lineage")

    # ============================================================================
    # 1. Initialization Tests
    # ============================================================================

    def test_tracker_initialization(self):
        """Test tracker initialization."""
        # Act
        tracker = LineageTracker()

        # Assert
        assert tracker.endpoint == "http://localhost:5000/api/v1/lineage"
        assert tracker.events == []

    def test_tracker_custom_endpoint(self):
        """Test tracker with custom endpoint."""
        # Act
        tracker = LineageTracker(endpoint="http://custom:8080/lineage")

        # Assert
        assert tracker.endpoint == "http://custom:8080/lineage"

    # ============================================================================
    # 2. Run ID Generation Tests
    # ============================================================================

    def test_generate_run_id_consistency(self, tracker):
        """Test run ID generation."""
        # Act
        run_id1 = tracker._generate_run_id("input1", "input2")
        run_id2 = tracker._generate_run_id("input1", "input2")

        # Assert - Same inputs may produce different IDs due to timestamp
        assert isinstance(run_id1, str)
        assert len(run_id1) == 32
        assert run_id1 != run_id2  # Different timestamps

    def test_generate_run_id_unique(self, tracker):
        """Test run IDs are unique for different inputs."""
        # Act
        run_id1 = tracker._generate_run_id("input_a")
        run_id2 = tracker._generate_run_id("input_b")

        # Assert
        assert run_id1 != run_id2

    # ============================================================================
    # 3. YAML to Neo4j Tracking Tests
    # ============================================================================

    def test_track_yaml_to_neo4j(self, tracker):
        """Test tracking YAML to Neo4j ingestion."""
        # Act
        with patch.object(tracker, '_emit') as mock_emit:
            event = tracker.track_yaml_to_neo4j(
                cities_version="1.0.0",
                festivals_version="2.0.0",
                records_seeded=150
            )

            # Assert
            assert event.job_name == "yaml-to-neo4j-seeding"
            assert event.inputs["cities_yaml"]["facets"]["version"] == "1.0.0"
            assert event.inputs["festivals_yaml"]["facets"]["version"] == "2.0.0"
            assert event.outputs["neo4j_graph"]["facets"]["records_seeded"] == 150
            mock_emit.assert_called_once_with(event)

    def test_track_yaml_to_neo4j_creates_run_id(self, tracker):
        """Test YAML tracking creates unique run ID."""
        # Act
        event = tracker.track_yaml_to_neo4j(
            cities_version="1.0.0",
            festivals_version="2.0.0",
            records_seeded=100
        )

        # Assert
        assert event.run_id is not None
        assert len(event.run_id) == 32

    # ============================================================================
    # 4. Campaign Generation Tracking Tests
    # ============================================================================

    def test_track_campaign_generation(self, tracker):
        """Test tracking campaign generation."""
        # Act
        with patch.object(tracker, '_emit') as mock_emit:
            event = tracker.track_campaign_generation(
                user_id="user_001",
                campaign_id="camp_123",
                llm_model="gemini-1.5-pro",
                tokens_used=250
            )

            # Assert
            assert event.run_id == "camp_123"
            assert event.job_name == "campaign-generation"
            assert event.inputs["user_request"]["facets"]["user_id"] == "user_001"
            assert event.inputs["llm_model"]["name"] == "gemini-1.5-pro"
            assert event.outputs["campaign"]["facets"]["tokens_used"] == 250
            assert event.outputs["campaign"]["facets"]["status"] == "generated"
            mock_emit.assert_called_once_with(event)

    def test_track_campaign_generation_multiple(self, tracker):
        """Test tracking multiple campaigns creates separate events."""
        # Act
        with patch.object(tracker, '_emit'):
            event1 = tracker.track_campaign_generation(
                user_id="user_001",
                campaign_id="camp_001",
                llm_model="gemini-1.5-pro",
                tokens_used=100
            )
            event2 = tracker.track_campaign_generation(
                user_id="user_002",
                campaign_id="camp_002",
                llm_model="gemini-1.5-flash",
                tokens_used=200
            )

        # Assert
        assert event1.run_id != event2.run_id
        assert event1.inputs["user_request"]["facets"]["user_id"] == "user_001"
        assert event2.inputs["user_request"]["facets"]["user_id"] == "user_002"

    # ============================================================================
    # 5. Event Emission Tests
    # ============================================================================

    def test_emit_stores_locally(self, tracker):
        """Test event is stored locally."""
        # Arrange
        event = LineageEvent(
            run_id="run_test",
            job_name="test-job",
            inputs={},
            outputs={}
        )

        # Act
        with patch('requests.post') as mock_post:
            tracker._emit(event)

        # Assert
        assert len(tracker.events) == 1
        assert tracker.events[0]["run"]["runId"] == "run_test"

    def test_emit_sends_to_endpoint(self, tracker):
        """Test event is sent to endpoint."""
        # Arrange
        event = LineageEvent(
            run_id="run_test",
            job_name="test-job",
            inputs={},
            outputs={}
        )

        # Act
        with patch('requests.post') as mock_post:
            tracker._emit(event)

            # Assert
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert call_args[0][0] == "http://test:5000/lineage"
            assert call_args[1]["json"]["job"]["name"] == "test-job"

    def test_emit_handles_endpoint_failure(self, tracker):
        """Test emission continues even if endpoint fails."""
        # Arrange
        event = LineageEvent(
            run_id="run_test",
            job_name="test-job",
            inputs={},
            outputs={}
        )

        # Act
        with patch('requests.post', side_effect=Exception("Connection error")) as mock_post:
            with patch('backend.services.lineage_tracker.logger') as mock_logger:
                tracker._emit(event)

                # Assert - Should not raise, should log debug
                mock_logger.debug.assert_called_once()

    def test_emit_logs_event(self, tracker):
        """Test emission logs the event."""
        # Arrange
        event = LineageEvent(
            run_id="run_test",
            job_name="test-job",
            inputs={},
            outputs={}
        )

        # Act
        with patch('requests.post'):
            with patch('backend.services.lineage_tracker.logger') as mock_logger:
                tracker._emit(event)

                # Assert
                mock_logger.info.assert_called_once()
                log_call = mock_logger.info.call_args[0][0]
                assert "Lineage: test-job" in log_call
                assert "run_test" in log_call

    # ============================================================================
    # 6. OpenLineage Compatibility Tests
    # ============================================================================

    def test_openlineage_schema_url(self, tracker):
        """Test events include OpenLineage schema URL."""
        # Act
        event = tracker.track_yaml_to_neo4j(
            cities_version="1.0.0",
            festivals_version="2.0.0",
            records_seeded=100
        )

        # Assert
        event_dict = event.to_dict()
        assert "schemaUrl" in event_dict
        assert "openlineage.io" in event_dict["schemaUrl"]

    def test_openlineage_producer_field(self, tracker):
        """Test events include producer field."""
        # Act
        event = tracker.track_yaml_to_neo4j(
            cities_version="1.0.0",
            festivals_version="2.0.0",
            records_seeded=100
        )

        # Assert
        event_dict = event.to_dict()
        assert "producer" in event_dict
        assert "github.com" in event_dict["producer"]

    def test_openlineage_namespace(self, tracker):
        """Test events use correct namespace."""
        # Act
        event = tracker.track_campaign_generation(
            user_id="user_001",
            campaign_id="camp_123",
            llm_model="gemini-1.5-pro",
            tokens_used=100
        )

        # Assert
        event_dict = event.to_dict()
        assert event_dict["job"]["namespace"] == "bharatmarket"

    # ============================================================================
    # 7. Event Storage Tests
    # ============================================================================

    def test_multiple_events_stored(self, tracker):
        """Test multiple events are stored."""
        # Act
        with patch('requests.post'):
            for i in range(5):
                tracker.track_yaml_to_neo4j(
                    cities_version=f"1.{i}.0",
                    festivals_version="2.0.0",
                    records_seeded=100
                )

        # Assert
        assert len(tracker.events) == 5

    def test_events_preserved_order(self, tracker):
        """Test events are stored in order."""
        # Act
        with patch('requests.post'):
            tracker.track_yaml_to_neo4j("1.0.0", "2.0.0", 100)
            tracker.track_yaml_to_neo4j("1.1.0", "2.0.0", 200)
            tracker.track_yaml_to_neo4j("1.2.0", "2.0.0", 300)

        # Assert
        assert tracker.events[0]["inputs"]["cities_yaml"]["facets"]["version"] == "1.0.0"
        assert tracker.events[1]["inputs"]["cities_yaml"]["facets"]["version"] == "1.1.0"
        assert tracker.events[2]["inputs"]["cities_yaml"]["facets"]["version"] == "1.2.0"

    # ============================================================================
    # 8. Edge Cases
    # ============================================================================

    def test_empty_inputs_outputs(self, tracker):
        """Test tracking with empty inputs/outputs."""
        # Act
        with patch('requests.post'):
            event = tracker.track_yaml_to_neo4j(
                cities_version="",
                festivals_version="",
                records_seeded=0
            )

        # Assert
        assert event.inputs["cities_yaml"]["facets"]["version"] == ""
        assert event.outputs["neo4j_graph"]["facets"]["records_seeded"] == 0

    def test_large_records_count(self, tracker):
        """Test tracking with large records count."""
        # Act
        with patch('requests.post'):
            event = tracker.track_yaml_to_neo4j(
                cities_version="1.0.0",
                festivals_version="2.0.0",
                records_seeded=1000000
            )

        # Assert
        assert event.outputs["neo4j_graph"]["facets"]["records_seeded"] == 1000000

    def test_special_characters_in_version(self, tracker):
        """Test tracking with special characters in version."""
        # Act
        with patch('requests.post'):
            event = tracker.track_yaml_to_neo4j(
                cities_version="1.0.0-beta+exp.sha.5114f85",
                festivals_version="2.0.0-alpha.1",
                records_seeded=100
            )

        # Assert
        assert "beta" in event.inputs["cities_yaml"]["facets"]["version"]
