import pytest
import uuid
from unittest.mock import MagicMock, patch
from backend.services.checkpointer import (
    CheckpointStateSnapshot,
    MemoryCheckpointer,
    PostgresCheckpointer,
    CheckpointerFactory,
    get_checkpointer_from_settings,
    PERSISTENCE_VERSION
)

def test_checkpoint_state_snapshot_to_dict():
    # line 32-39
    snapshot = CheckpointStateSnapshot(
        thread_id="t1",
        checkpoint_id="c1",
        state={"data": 1},
        previous_checkpoint_id=None,
        metadata={"user": "test"}
    )
    d = snapshot.to_dict()
    assert d["threadId"] == "t1"
    assert d["checkpointId"] == "c1"
    assert d["version"] == PERSISTENCE_VERSION

def test_checkpointer_atomic_retry_and_validate():
    # lines 98-117 (save_atomic retry loop)
    class MockCheckpointer(MemoryCheckpointer):
        def __init__(self):
            super().__init__()
            self.save_calls = 0
        def save(self, checkpoint, **kwargs):
            self.save_calls += 1
            if self.save_calls < 2:
                raise Exception("Transient Error")
            super().save(checkpoint, **kwargs)

    cp = MockCheckpointer()
    tid = "thread1"
    cid = cp.save_atomic({"state": "ok", "thread_id": tid}, tid)
    assert cp.save_calls == 2 # Succeeded on 2nd attempt
    assert cp._previous_checkpoints[tid] == cid

    # Final failure (lines 113-114)
    with patch.object(cp, 'save', side_effect=Exception("Final Fail")):
        with pytest.raises(Exception):
            cp.save_atomic({"state": "ok", "thread_id": tid}, tid)

    # validate_checkpoint (lines 128-129)
    assert cp.validate_checkpoint({"state": {}, "thread_id": "1"}) is True
    assert cp.validate_checkpoint({"state": {}}) is False

def test_checkpointer_rollback_and_snapshot():
    # lines 140-155 (rollback), 166-176 (get_state_snapshot)
    cp = MemoryCheckpointer()
    tid = "t2"
    
    # Snapshot of non-existent (line 168)
    assert cp.get_state_snapshot(tid) is None
    
    # Save a sequence
    c1_id = cp.save_atomic({"state": "v1", "thread_id": tid}, tid)
    c2_id = cp.save_atomic({"state": "v2", "thread_id": tid}, tid)
    
    # Rollback logic (lines 149-155)
    # The current implementation returns current as fallback if previous exists
    res = cp.rollback(tid)
    assert res["_checkpoint_id"] == c2_id
    assert res["_previous_checkpoint_id"] == c1_id
    
    # Snapshot success
    snapshot = cp.get_state_snapshot(tid)
    assert snapshot.checkpoint_id == c2_id
    assert snapshot.state == "v2"

def test_memory_checkpointer_lazy_init():
    # _get_saver() returns a MemorySaver instance on first call (lazy init)
    # and caches it — second call returns the same object.
    cp = MemoryCheckpointer()
    from langgraph.checkpoint.memory import MemorySaver
    saver = cp._get_saver()
    assert saver is not None
    assert isinstance(saver, MemorySaver)
    # Cached — same object returned on subsequent calls
    assert cp._get_saver() is saver

def test_memory_checkpointer_history():
    # lines 228-231
    cp = MemoryCheckpointer()
    assert cp.get_checkpoint_history("none") == []
    cp.save({"thread_id": "h1", "data": 1})
    assert len(cp.get_checkpoint_history("h1")) == 1

def test_postgres_checkpointer_coverage():
    # lines 263-269
    cp = PostgresCheckpointer(connection_string="")
    assert cp.is_available() is False
    
    cp.connection_string = "postgresql://test"
    with patch("langgraph.checkpoint.postgres.PostgresSaver.from_conn_string") as mock_pg:
        assert cp.is_available() is True
        mock_pg.assert_called()
        
    # save_atomic_with_transaction (line 280)
    with patch.object(cp, 'save_atomic', return_value="cid") as mock_save:
        assert cp.save_atomic_with_transaction({}, "t") == "cid"

def test_checkpointer_factory_coverage():
    # lines 297-312
    # Memory
    assert isinstance(CheckpointerFactory.create("memory"), MemoryCheckpointer)
    assert isinstance(CheckpointerFactory.create(None), MemoryCheckpointer)
    
    # Postgres success
    with patch("backend.services.checkpointer.PostgresCheckpointer") as mock_pg_cls:
        assert CheckpointerFactory.create("postgres", "url") is not None
        
    # Postgres missing URL (line 304)
    assert CheckpointerFactory.create("postgres", None) is None
    
    # Postgres error (line 309)
    with patch("backend.services.checkpointer.PostgresCheckpointer", side_effect=Exception("Crash")):
        assert CheckpointerFactory.create("postgres", "url") is None
        
    # Invalid mode (line 312)
    assert CheckpointerFactory.create("invalid") is None

def test_get_checkpointer_from_settings_coverage():
    # lines 320-328
    with patch("backend.services.checkpointer.get_settings") as mock_get_settings:
        mock_settings = mock_get_settings.return_value
        mock_settings.langgraph_checkpointer = "memory"
        res = get_checkpointer_from_settings()
        assert isinstance(res, MemoryCheckpointer)
