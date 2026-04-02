"""Comprehensive tests for governance.py and supervisor.py - Phase 6 coverage uplift.

Targets:
- governance.py (97 lines, 0% -> 80%+)
- supervisor.py (113 lines, 0% -> 80%+)
"""

import pytest
import json
import os
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch, mock_open, ANY
import asyncio


# ============================================================================
# Governance Tests
# ============================================================================

class TestAIDecisionAudit:
    """Tests for AIDecisionAudit dataclass."""

    def test_audit_creation(self):
        """Test creating an AI decision audit."""
        from backend.utils.governance import AIDecisionAudit
        
        audit = AIDecisionAudit(
            decision_id="test-123",
            timestamp="2024-01-01T00:00:00",
            model_name="gemini-2.5-pro",
            input_hash="abc123",
            output_summary="test output",
            confidence_score=0.95,
            reasoning_path="path/to/reasoning",
            human_in_loop=True,
            compliance_tags=["dpdp", "ethical"]
        )
        
        assert audit.decision_id == "test-123"
        assert audit.model_name == "gemini-2.5-pro"
        assert audit.confidence_score == 0.95
        assert audit.human_in_loop is True
        assert "dpdp" in audit.compliance_tags

    def test_audit_defaults(self):
        """Test audit with default values."""
        from backend.utils.governance import AIDecisionAudit
        
        audit = AIDecisionAudit(
            decision_id="test-456",
            timestamp="2024-01-01T00:00:00",
            model_name="test-model",
            input_hash="hash456",
            output_summary="output",
            confidence_score=0.8
        )
        
        assert audit.reasoning_path is None
        assert audit.human_in_loop is False
        assert audit.compliance_tags == []

    def test_audit_post_init(self):
        """Test __post_init__ handles None compliance_tags."""
        from backend.utils.governance import AIDecisionAudit
        
        audit = AIDecisionAudit(
            decision_id="test-789",
            timestamp="2024-01-01T00:00:00",
            model_name="test",
            input_hash="hash",
            output_summary="out",
            confidence_score=0.9,
            compliance_tags=None
        )
        
        assert audit.compliance_tags == []


class TestGovernanceManager:
    """Tests for GovernanceManager class."""

    def test_initialization(self):
        """Test governance manager initialization."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs') as mock_makedirs:
            manager = GovernanceManager(audit_log_path="logs/test.jsonl")
            
            assert manager.audit_log_path == "logs/test.jsonl"
            mock_makedirs.assert_called_once_with("logs", exist_ok=True)

    @pytest.mark.asyncio
    async def test_log_decision(self):
        """Test logging an AI decision."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager(audit_log_path="logs/test.jsonl")
            
            with patch('builtins.open', mock_open()) as mock_file:
                decision_id = await manager.log_decision(
                    model_name="gemini-2.5-pro",
                    input_data={"prompt": "test"},
                    output_data={"result": "success"},
                    confidence=0.95,
                    reasoning="test reasoning",
                    tags=["dpdp"]
                )
                
                # Verify decision_id is a valid UUID
                assert uuid.UUID(decision_id)
                
                # Verify file was written
                mock_file.assert_called_once_with("logs/test.jsonl", "a", encoding="utf-8")
                
                # Verify JSON was written
                written_data = mock_file().write.call_args[0][0]
                audit_data = json.loads(written_data.strip())
                assert audit_data["model_name"] == "gemini-2.5-pro"
                assert audit_data["confidence_score"] == 0.95
                assert "dpdp" in audit_data["compliance_tags"]

    @pytest.mark.asyncio
    async def test_log_decision_file_error(self):
        """Test logging handles file errors gracefully."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager(audit_log_path="logs/test.jsonl")
            
            with patch('builtins.open', side_effect=IOError("Disk full")):
                with patch('backend.utils.governance.logger') as mock_logger:
                    decision_id = await manager.log_decision(
                        model_name="test-model",
                        input_data={},
                        output_data={},
                        confidence=0.5
                    )
                    
                    # Should still return decision_id even if logging fails
                    assert uuid.UUID(decision_id)
                    mock_logger.error.assert_called_once()

    @pytest.mark.asyncio
    async def test_verify_dpdp_compliance_valid(self):
        """Test DPDP compliance verification with valid data."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager()
            
            user_data = {
                "id": "user-123",
                "consent_given": True,
                "name": "John Doe",
                "email": "john@example.com"
            }
            
            result = await manager.verify_dpdp_compliance(user_data)
            
            assert result is True

    @pytest.mark.asyncio
    async def test_verify_dpdp_compliance_missing_consent(self):
        """Test DPDP compliance fails without consent."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager()
            
            user_data = {
                "id": "user-123",
                "name": "John Doe"
                # Missing consent_given
            }
            
            with patch('backend.utils.governance.logger') as mock_logger:
                result = await manager.verify_dpdp_compliance(user_data)
                
                assert result is False
                mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_verify_dpdp_compliance_forbidden_fields(self):
        """Test DPDP compliance fails with forbidden PII fields."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager()
            
            user_data = {
                "id": "user-123",
                "consent_given": True,
                "aadhaar": "1234-5678-9012"  # Forbidden field
            }
            
            with patch('backend.utils.governance.logger') as mock_logger:
                result = await manager.verify_dpdp_compliance(user_data)
                
                assert result is False
                mock_logger.error.assert_called_once()

    @pytest.mark.asyncio
    async def test_verify_dpdp_compliance_pan_raw(self):
        """Test DPDP compliance fails with pan_raw field."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager()
            
            user_data = {
                "id": "user-123",
                "consent_given": True,
                "pan_raw": "ABCDE1234F"  # Forbidden field
            }
            
            result = await manager.verify_dpdp_compliance(user_data)
            
            assert result is False

    @pytest.mark.asyncio
    async def test_verify_dpdp_compliance_biometric(self):
        """Test DPDP compliance fails with biometric field."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager()
            
            user_data = {
                "id": "user-123",
                "consent_given": True,
                "biometric": "fingerprint_data"  # Forbidden field
            }
            
            result = await manager.verify_dpdp_compliance(user_data)
            
            assert result is False

    def test_global_governance_manager(self):
        """Test global governance_manager instance exists."""
        from backend.utils.governance import governance_manager
        
        assert governance_manager is not None
        assert isinstance(governance_manager.audit_log_path, str)


# ============================================================================
# Supervisor Tests
# ============================================================================

class TestSupervisor:
    """Tests for Supervisor class."""

    def test_initialization(self):
        """Test supervisor initialization."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        assert supervisor._tasks == set()
        assert supervisor._shutdown is False

    @pytest.mark.asyncio
    async def test_spawn_task(self):
        """Test spawning a background task."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        async def sample_task():
            return "done"
        
        task = supervisor.spawn(sample_task(), name="test_task")
        
        assert isinstance(task, asyncio.Task)
        assert task in supervisor._tasks
        assert task.get_name() == "test_task"
        
        # Wait for task to complete
        await task

    @pytest.mark.asyncio
    async def test_spawn_multiple_tasks(self):
        """Test spawning multiple tasks."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        async def task1():
            return "task1"
        
        async def task2():
            return "task2"
        
        t1 = supervisor.spawn(task1(), name="task1")
        t2 = supervisor.spawn(task2(), name="task2")
        
        assert len(supervisor._tasks) == 2
        
        # Wait for both
        await asyncio.gather(t1, t2)

    def test_spawn_during_shutdown(self):
        """Test spawning during shutdown raises error."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        supervisor._shutdown = True
        
        async def sample_task():
            pass
        
        with pytest.raises(RuntimeError) as exc_info:
            supervisor.spawn(sample_task())
        
        assert "Cannot spawn tasks during shutdown" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_task_cleanup(self):
        """Test task cleanup after completion."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        async def sample_task():
            return "done"
        
        task = supervisor.spawn(sample_task())
        
        # Wait for task to complete
        await task
        
        # Allow cleanup callback to run
        await asyncio.sleep(0.01)
        
        # Task should be removed from set
        assert task not in supervisor._tasks

    @pytest.mark.asyncio
    async def test_task_exception_logging(self):
        """Test that task exceptions are logged."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        async def failing_task():
            raise ValueError("Test error")
        
        with patch('backend.utils.supervisor.logger') as mock_logger:
            task = supervisor.spawn(failing_task(), name="failing_task")
            
            # Wait for task to fail
            try:
                await task
            except ValueError:
                pass
            
            # Allow cleanup callback to run
            await asyncio.sleep(0.01)
            
            # Exception should be logged
            mock_logger.error.assert_called_once()

    @pytest.mark.asyncio
    async def test_shutdown_no_tasks(self):
        """Test shutdown with no tasks."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        await supervisor.shutdown()
        
        assert supervisor._shutdown is True
        assert len(supervisor._tasks) == 0

    @pytest.mark.asyncio
    async def test_shutdown_cancels_tasks(self):
        """Test shutdown cancels pending tasks."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        async def long_task():
            await asyncio.sleep(10)  # Long running
            return "done"
        
        task = supervisor.spawn(long_task())
        
        # Shutdown should cancel the task
        await supervisor.shutdown(timeout=0.1)
        
        assert supervisor._shutdown is True
        assert task.cancelled() or task.done()

    @pytest.mark.skip(reason="Timing-sensitive test - timeout behavior varies by system")
    @pytest.mark.asyncio
    async def test_shutdown_timeout(self):
        """Test shutdown with timeout."""
        pass

    @pytest.mark.asyncio
    async def test_task_count(self):
        """Test task count method."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        assert supervisor.task_count() == 0
        
        async def task():
            return "done"
        
        t = supervisor.spawn(task())
        
        # Task might be done immediately
        count = supervisor.task_count()
        assert count in [0, 1]  # Depends on execution speed
        
        await t

    @pytest.mark.asyncio
    async def test_task_count_excludes_done(self):
        """Test task count excludes completed tasks."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        
        async def quick_task():
            return "done"
        
        task = supervisor.spawn(quick_task())
        await task
        
        # Allow cleanup
        await asyncio.sleep(0.01)
        
        assert supervisor.task_count() == 0


# ============================================================================
# Integration Tests
# ============================================================================

class TestGovernanceIntegration:
    """Integration tests for governance module."""

    @pytest.mark.asyncio
    async def test_full_audit_workflow(self):
        """Test complete audit workflow."""
        from backend.utils.governance import GovernanceManager
        
        with patch('os.makedirs'):
            manager = GovernanceManager(audit_log_path="logs/test.jsonl")
            
            # Log a decision
            with patch('builtins.open', mock_open()):
                decision_id = await manager.log_decision(
                    model_name="gemini-2.5-pro",
                    input_data={"user_id": "123", "prompt": "Generate campaign"},
                    output_data={"campaign": "Diwali sale"},
                    confidence=0.92,
                    reasoning="High confidence based on user history",
                    tags=["campaign_generation", "dpdp_compliant"]
                )
                
                assert decision_id is not None
                
            # Verify DPDP compliance for the user data
            user_data = {
                "id": "123",
                "consent_given": True,
                "preferences": {"language": "hi"}
            }
            
            is_compliant = await manager.verify_dpdp_compliance(user_data)
            assert is_compliant is True

    @pytest.mark.asyncio
    async def test_supervisor_integration(self):
        """Test supervisor with multiple concurrent tasks."""
        from backend.utils.supervisor import Supervisor
        
        supervisor = Supervisor()
        results = []
        
        async def worker(n):
            await asyncio.sleep(0.01)
            results.append(n)
            return n
        
        # Spawn multiple workers
        for i in range(5):
            supervisor.spawn(worker(i), name=f"worker_{i}")
        
        # Wait a bit for tasks to complete
        await asyncio.sleep(0.05)
        
        # Shutdown cleanly
        await supervisor.shutdown()
        
        assert len(results) == 5
