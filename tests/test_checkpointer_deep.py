"""Deep behavioral tests for Checkpointer - Persistence 2.0 Resilience.

Batch 5: 2026 Infrastructure & Lineage
- Atomic retry logic and failure recovery
- Rollback state machines
- Factory and Settings integration
- Lazy loading implementation
"""

import pytest
from unittest.mock import patch, MagicMock
from backend.services.checkpointer import (
    Checkpointer,
    MemoryCheckpointer,
    PostgresCheckpointer,
    CheckpointerFactory,
    get_checkpointer_from_settings,
    ATOMIC_RETRY_ATTEMPTS,
)

class ConcreteCheckpointer(Checkpointer):
    """Concrete implementation for testing abstract base class."""
    def save(self, checkpoint: dict, **kwargs) -> None:
        if kwargs.get('fail'): raise Exception("Simulated Failure")
        self.last_saved = checkpoint
    def load(self, thread_id: str) -> dict: return self.last_saved if hasattr(self, 'last_saved') else None
    def is_available(self) -> bool: return True

def test_atomic_retry_logic():
    """Verify save_atomic retries on failure (Lines 112-117)."""
    cp = ConcreteCheckpointer()
    checkpoint = {"state": "s1", "thread_id": "t1"}
    
    # Simulate 2 failures then 1 success
    with patch.object(cp, 'save', side_effect=[Exception("E1"), Exception("E2"), None]):
        cid = cp.save_atomic(checkpoint, "t1")
        assert cid is not None
        assert cp.save.call_count == 3

def test_rollback_edge_cases():
    """Verify rollback handles missing states (Lines 142, 147, 151)."""
    cp = ConcreteCheckpointer()
    
    # 1. No current ID (Line 142)
    assert cp.rollback("new_thread") is None
    
    # 2. Load fails (Line 147)
    cp._previous_checkpoints["t1"] = "cid1"
    with patch.object(cp, 'load', return_value=None):
        assert cp.rollback("t1") is None
        
    # 3. No previous ID (Line 151)
    cp.last_saved = {"_checkpoint_id": "cid1"} # No _previous_checkpoint_id
    assert cp.rollback("t1") is None

def test_get_state_snapshot_fail():
    """Verify snapshot handles load failure (Line 168)."""
    cp = ConcreteCheckpointer()
    with patch.object(cp, 'load', return_value=None):
        assert cp.get_state_snapshot("t1") is None

def test_memory_checkpointer_internals():
    """Verify MemoryCheckpointer lazy loading and history (Lines 192-195, 213, 226)."""
    mcp = MemoryCheckpointer()
    
    # Lazy loader (Line 192-195) - skip if langgraph not available
    try:
        with patch("langgraph.checkpoint.memory.InMemorySaver", return_value=MagicMock()) as mock_saver:
            saver = mcp.get_saver()
            assert saver is not None
            mock_saver.assert_called_once()
    except (ImportError, AttributeError):
        pytest.skip("langgraph not available")
        
    # History empty (Line 226)
    assert mcp.get_checkpoint_history("nonexistent") == []

def test_postgres_checkpointer_stubs():
    """Verify PostgresCheckpointer stubs (Lines 243-246, 251, 255, 261-265, 276)."""
    pcp = PostgresCheckpointer("dbname=test")
    
    # Stub calls
    pcp.save({}, fail=False) # Line 251 - Pass
    assert pcp.load("t1") is None # Line 255 - Pass
    
    # Availability error path (Line 261-265)
    with patch.object(pcp, '_get_saver', side_effect=Exception("DB Error")):
        assert pcp.is_available() is False
        
    # Atomic with transaction (Line 276)
    with patch.object(pcp, 'save_atomic', return_value="cid"):
        assert pcp.save_atomic_with_transaction({}, "t1") == "cid"

def test_factory_and_settings_integration():
    """Verify factory error paths and settings loading (Lines 299-306, 316-321)."""
    # Factory postgres fail (Line 299-306)
    assert CheckpointerFactory.create("postgres", connection_string=None) is None
    
    with patch("backend.services.checkpointer.PostgresCheckpointer", side_effect=Exception("Crash")):
        assert CheckpointerFactory.create("postgres", "url") is None
        
    # Settings integration (Line 316-321)
    mock_settings = MagicMock()
    mock_settings.langgraph_checkpointer = "memory"
    mock_settings.langgraph_postgres_url = None
    
    with patch("config.settings.get_settings", return_value=mock_settings):
        cp = get_checkpointer_from_settings()
        assert isinstance(cp, MemoryCheckpointer)


# =============================================================================
# Additional Tests for 90%+ Coverage
# =============================================================================

def test_checkpoint_state_snapshot_to_dict():
    """Test CheckpointStateSnapshot.to_dict (Line 32-39)."""
    from backend.services.checkpointer import CheckpointStateSnapshot, PERSISTENCE_VERSION
    
    snapshot = CheckpointStateSnapshot(
        thread_id="t1",
        checkpoint_id="cid1",
        state={"key": "value"},
        previous_checkpoint_id="prev_cid",
        metadata={"meta": "data"}
    )
    
    result = snapshot.to_dict()
    
    assert result["threadId"] == "t1"
    assert result["checkpointId"] == "cid1"
    assert result["state"]["key"] == "value"
    assert result["previousCheckpointId"] == "prev_cid"
    assert result["metadata"]["meta"] == "data"
    assert result["version"] == PERSISTENCE_VERSION


def test_validate_checkpoint():
    """Test validate_checkpoint method (Lines 128-129)."""
    cp = ConcreteCheckpointer()
    
    # Valid checkpoint
    valid = {"state": {}, "thread_id": "t1"}
    assert cp.validate_checkpoint(valid) is True
    
    # Missing state
    missing_state = {"thread_id": "t1"}
    assert cp.validate_checkpoint(missing_state) is False
    
    # Missing thread_id
    missing_thread = {"state": {}}
    assert cp.validate_checkpoint(missing_thread) is False


def test_save_atomic_all_attempts_fail():
    """Test save_atomic when all retries fail (Lines 112-117)."""
    cp = ConcreteCheckpointer()
    checkpoint = {"state": "s1", "thread_id": "t1"}
    
    # All attempts fail
    with patch.object(cp, 'save', side_effect=Exception("Always fails")):
        with pytest.raises(Exception):
            cp.save_atomic(checkpoint, "t1")
        
        assert cp.save.call_count == ATOMIC_RETRY_ATTEMPTS


def test_rollback_returns_current():
    """Test rollback returns current checkpoint (Line 155)."""
    cp = ConcreteCheckpointer()
    
    # Setup: save a checkpoint
    checkpoint = {"state": "s1", "thread_id": "t1", "_checkpoint_id": "cid1", "_previous_checkpoint_id": "prev1"}
    cp.save(checkpoint)
    cp._previous_checkpoints["t1"] = "cid1"
    
    # Rollback should return current as fallback
    result = cp.rollback("t1")
    assert result is not None


@pytest.mark.asyncio
async def test_memory_checkpointer_save_with_kwargs():
    """Test MemoryCheckpointer.save with kwargs (Lines 199-201)."""
    mcp = MemoryCheckpointer()
    
    checkpoint = {"state": "test", "thread_id": "t1"}
    # Should handle kwargs gracefully
    mcp.save(checkpoint, extra_param="test")
    
    assert mcp._checkpoints["t1"] == checkpoint


def test_memory_checkpointer_is_available():
    """Test MemoryCheckpointer.is_available (Line 209)."""
    mcp = MemoryCheckpointer()
    assert mcp.is_available() is True


def test_memory_checkpointer_get_checkpoint_history():
    """Test get_checkpoint_history with existing checkpoint (Lines 224-227)."""
    mcp = MemoryCheckpointer()
    
    # No checkpoint
    assert mcp.get_checkpoint_history("nonexistent") == []
    
    # With checkpoint
    checkpoint = {"state": "test", "thread_id": "t1"}
    mcp._checkpoints["t1"] = checkpoint
    
    history = mcp.get_checkpoint_history("t1")
    assert len(history) == 1
    assert history[0] == checkpoint


def test_postgres_checkpointer_no_connection_string():
    """Test PostgresCheckpointer without connection string (Line 260)."""
    pcp = PostgresCheckpointer("")
    assert pcp.is_available() is False


def test_postgres_checkpointer_get_saver_cached():
    """Test PostgresCheckpointer._get_saver caches result (Lines 243-246, 269)."""
    pcp = PostgresCheckpointer("dbname=test")
    
    # First call should initialize - skip if langgraph not available
    try:
        with patch("langgraph.checkpoint.postgres.PostgresSaver") as mock_saver:
            mock_instance = MagicMock()
            mock_saver.from_conn_string.return_value = mock_instance
            
            saver1 = pcp._get_saver()
            assert saver1 is mock_instance
            mock_saver.from_conn_string.assert_called_once()
            
            # Second call should use cached value
            saver2 = pcp._get_saver()
            assert saver2 is saver1
            # Should not call from_conn_string again
            mock_saver.from_conn_string.assert_called_once()
    except (ImportError, AttributeError):
        pytest.skip("langgraph postgres not available")


def test_factory_create_memory_mode():
    """Test factory creates MemoryCheckpointer (Line 295-296)."""
    cp = CheckpointerFactory.create("memory")
    assert isinstance(cp, MemoryCheckpointer)
    
    # Test default mode
    cp_default = CheckpointerFactory.create(None)
    assert isinstance(cp_default, MemoryCheckpointer)


def test_factory_create_unknown_mode():
    """Test factory returns None for unknown mode (Line 308)."""
    cp = CheckpointerFactory.create("unknown_mode")
    assert cp is None


def test_memory_checkpointer_load():
    """Test MemoryCheckpointer.load method (Line 205)."""
    mcp = MemoryCheckpointer()
    
    # Load non-existent
    assert mcp.load("nonexistent") is None
    
    # Save and load
    checkpoint = {"state": "test", "thread_id": "t1"}
    mcp.save(checkpoint)
    
    loaded = mcp.load("t1")
    assert loaded is not None
    assert loaded["state"] == "test"


def test_memory_checkpointer_load_default_thread():
    """Test MemoryCheckpointer.load with default thread_id (Lines 199, 205)."""
    mcp = MemoryCheckpointer()
    
    # Save without thread_id in checkpoint uses default
    checkpoint = {"state": "test"}  # No thread_id
    mcp.save(checkpoint)
    
    # Should be accessible under "default"
    loaded = mcp.load("default")
    assert loaded is not None


def test_checkpoint_state_snapshot_minimal():
    """Test CheckpointStateSnapshot with minimal data."""
    from backend.services.checkpointer import CheckpointStateSnapshot
    
    snapshot = CheckpointStateSnapshot(
        thread_id="t1",
        checkpoint_id="cid1",
        state={}
    )
    
    result = snapshot.to_dict()
    assert result["threadId"] == "t1"
    assert result["previousCheckpointId"] is None
    assert result["metadata"] is None


def test_save_atomic_success_first_attempt():
    """Test save_atomic succeeds on first attempt."""
    cp = ConcreteCheckpointer()
    checkpoint = {"state": "s1", "thread_id": "t1"}
    
    cid = cp.save_atomic(checkpoint, "t1")
    
    assert cid is not None
    assert "t1" in cp._previous_checkpoints


def test_get_state_snapshot_with_data():
    """Test get_state_snapshot returns proper snapshot."""
    cp = ConcreteCheckpointer()
    
    checkpoint = {
        "state": {"key": "value"},
        "thread_id": "t1",
        "_checkpoint_id": "cid1",
        "_previous_checkpoint_id": "prev1",
        "metadata": {"meta": "data"}
    }
    cp.save(checkpoint)
    
    snapshot = cp.get_state_snapshot("t1")
    
    assert snapshot is not None
    assert snapshot.thread_id == "t1"
    assert snapshot.checkpoint_id == "cid1"
    assert snapshot.previous_checkpoint_id == "prev1"
    assert snapshot.metadata == {"meta": "data"}


def test_postgres_save_atomic_with_transaction():
    """Test PostgresCheckpointer.save_atomic_with_transaction."""
    pcp = PostgresCheckpointer("dbname=test")
    
    # Mock the parent save_atomic
    with patch.object(pcp, 'save_atomic', return_value="test_cid") as mock_save:
        result = pcp.save_atomic_with_transaction({}, "t1")
        assert result == "test_cid"
        mock_save.assert_called_once_with({}, "t1")


def test_postgres_checkpointer_get_saver_method():
    """Test PostgresCheckpointer.get_saver public method (Line 269)."""
    pcp = PostgresCheckpointer("dbname=test")
    
    # Mock _get_saver
    with patch.object(pcp, '_get_saver', return_value=MagicMock()) as mock_get:
        result = pcp.get_saver()
        assert result is not None
        mock_get.assert_called_once()


def test_memory_checkpointer_get_saver_method():
    """Test MemoryCheckpointer.get_saver public method (Line 213)."""
    mcp = MemoryCheckpointer()
    
    # Mock _get_saver
    with patch.object(mcp, '_get_saver', return_value=MagicMock()) as mock_get:
        result = mcp.get_saver()
        assert result is not None
        mock_get.assert_called_once()

