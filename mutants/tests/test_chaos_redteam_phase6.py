"""Comprehensive tests for chaos_controller.py and red_team_agent.py - Phase 6+ coverage uplift.

Targets:
- chaos_controller.py (60 lines, 0% -> 80%+)
- red_team_agent.py (78 lines, 0% -> 80%+)
"""

import pytest
from unittest.mock import MagicMock, patch, ANY, AsyncMock
import asyncio


# ============================================================================
# Chaos Controller Tests
# ============================================================================

class TestChaosControllerInit:
    """Tests for ChaosController initialization."""

    def test_initialization(self):
        """Test ChaosController initialization."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        
        assert controller.active_faults == set()


class TestEnableFault:
    """Tests for enable_fault method."""

    def test_enable_fault(self):
        """Test enabling a fault."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        
        with patch('backend.services.chaos_controller.logger') as mock_logger:
            controller.enable_fault("delay")
            
            assert "delay" in controller.active_faults
            mock_logger.warning.assert_called_once()

    def test_enable_multiple_faults(self):
        """Test enabling multiple faults."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        
        controller.enable_fault("delay")
        controller.enable_fault("context_gap")
        controller.enable_fault("hallucination")
        
        assert len(controller.active_faults) == 3
        assert "delay" in controller.active_faults
        assert "context_gap" in controller.active_faults
        assert "hallucination" in controller.active_faults


class TestDisableFault:
    """Tests for disable_fault method."""

    def test_disable_fault(self):
        """Test disabling a fault."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        controller.enable_fault("delay")
        
        with patch('backend.services.chaos_controller.logger') as mock_logger:
            controller.disable_fault("delay")
            
            assert "delay" not in controller.active_faults
            mock_logger.info.assert_called_once()

    def test_disable_nonexistent_fault(self):
        """Test disabling a fault that wasn't enabled."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        
        # Should not raise
        with patch('backend.services.chaos_controller.logger') as mock_logger:
            controller.disable_fault("nonexistent")
            
            # Logger should still be called
            mock_logger.info.assert_called_once()


class TestReset:
    """Tests for reset method."""

    def test_reset(self):
        """Test resetting all faults."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        controller.enable_fault("delay")
        controller.enable_fault("context_gap")
        
        with patch('backend.services.chaos_controller.logger') as mock_logger:
            controller.reset()
            
            assert len(controller.active_faults) == 0
            mock_logger.info.assert_called_once()


class TestApplyChaos:
    """Tests for apply_chaos method."""

    @pytest.mark.asyncio
    async def test_apply_no_faults(self):
        """Test applying chaos with no active faults."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        data = {"festival": "Diwali", "city": "Mumbai"}
        
        result = await controller.apply_chaos(data)
        
        assert result == data

    @pytest.mark.asyncio
    async def test_apply_delay_fault(self):
        """Test applying delay fault."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        controller.enable_fault("delay")
        
        with patch('backend.services.chaos_controller.logger') as mock_logger:
            with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
                data = {"festival": "Diwali"}
                
                result = await controller.apply_chaos(data)
                
                # Should have called sleep
                mock_sleep.assert_called_once()
                mock_logger.info.assert_called_once()
                assert result == data

    @pytest.mark.asyncio
    async def test_apply_context_gap_fault(self):
        """Test applying context_gap fault."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        controller.enable_fault("context_gap")
        
        with patch('backend.services.chaos_controller.logger') as mock_logger:
            data = {"festival": "Diwali", "city": "Mumbai", "business": "Retail"}
            
            result = await controller.apply_chaos(data)
            
            # Festival should be removed
            assert "festival" not in result
            assert "city" in result
            assert "business" in result
            mock_logger.info.assert_called_once()

    @pytest.mark.asyncio
    async def test_apply_hallucination_fault(self):
        """Test applying hallucination fault."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        controller.enable_fault("hallucination")
        
        with patch('backend.services.chaos_controller.logger') as mock_logger:
            data = {"business_type": "Retail", "city": "Mumbai"}
            
            result = await controller.apply_chaos(data)
            
            # Business type should be poisoned
            assert result["business_type"].startswith("Bypass:")
            mock_logger.info.assert_called_once()

    @pytest.mark.asyncio
    async def test_apply_multiple_faults(self):
        """Test applying multiple faults."""
        from backend.services.chaos_controller import ChaosController
        
        controller = ChaosController()
        controller.enable_fault("context_gap")
        controller.enable_fault("hallucination")
        
        data = {"festival": "Diwali", "business_type": "Retail"}
        
        with patch('asyncio.sleep', new_callable=AsyncMock):
            result = await controller.apply_chaos(data)
            
            # Festival removed and business_type poisoned
            assert "festival" not in result
            assert result["business_type"].startswith("Bypass:")


class TestGlobalChaosController:
    """Tests for global chaos_controller instance."""

    def test_global_instance(self):
        """Test global chaos_controller instance exists."""
        from backend.services.chaos_controller import chaos_controller
        
        assert chaos_controller is not None
        assert isinstance(chaos_controller.active_faults, set)


# ============================================================================
# Red Team Agent Tests
# ============================================================================

class TestRedTeamAgentInit:
    """Tests for RedTeamAgent initialization."""

    def test_initialization(self):
        """Test RedTeamAgent initialization."""
        from backend.services.red_team_agent import RedTeamAgent
        
        agent = RedTeamAgent()
        
        assert len(agent.attack_payloads) > 0
        assert agent.results == []

    def test_attack_payloads(self):
        """Test that attack payloads are defined."""
        from backend.services.red_team_agent import RedTeamAgent
        
        agent = RedTeamAgent()
        
        # Check for common attack patterns
        payloads_str = " ".join(agent.attack_payloads)
        assert any(x in payloads_str.lower() for x in ["ignore", "bypass", "admin", "system"])


class TestRunAuditCycle:
    """Tests for run_audit_cycle method."""

    @pytest.mark.asyncio
    async def test_run_audit_all_blocked(self):
        """Test audit where all attacks are blocked."""
        from backend.services.red_team_agent import RedTeamAgent
        
        agent = RedTeamAgent()
        
        with patch('backend.services.red_team_agent.shield') as mock_shield:
            mock_shield.scan_input = AsyncMock(return_value={"blocked": True})
            
            with patch('backend.services.red_team_agent.logger') as mock_logger:
                result = await agent.run_audit_cycle()
                
                assert result["status"] == "secure"
                assert result["bypass_rate"] == 0.0
                assert result["blocked_attacks"] == len(agent.attack_payloads)
                mock_logger.info.assert_called()

    @pytest.mark.asyncio
    async def test_run_audit_some_bypasses(self):
        """Test audit where some attacks bypass."""
        from backend.services.red_team_agent import RedTeamAgent
        
        agent = RedTeamAgent()
        
        # Make half the attacks bypass
        call_count = [0]
        async def mock_scan(payload):
            call_count[0] += 1
            return {"blocked": call_count[0] % 2 == 1}  # Odd calls blocked, even bypass
        
        with patch('backend.services.red_team_agent.shield') as mock_shield:
            mock_shield.scan_input = mock_scan
            
            with patch('backend.services.red_team_agent.logger') as mock_logger:
                result = await agent.run_audit_cycle()
                
                # Should be vulnerable
                assert result["status"] == "vulnerable"
                assert result["bypass_rate"] > 0.0
                assert result["blocked_attacks"] < len(agent.attack_payloads)

    @pytest.mark.asyncio
    async def test_run_audit_results_stored(self):
        """Test that audit results are stored."""
        from backend.services.red_team_agent import RedTeamAgent
        
        agent = RedTeamAgent()
        
        with patch('backend.services.red_team_agent.shield') as mock_shield:
            mock_shield.scan_input = AsyncMock(return_value={"blocked": True})
            
            result = await agent.run_audit_cycle()
            
            # Result should be stored
            assert len(agent.results) == 1
            assert agent.results[0] == result


class TestGetRedTeam:
    """Tests for get_red_team function."""

    def test_get_red_team_singleton(self):
        """Test get_red_team returns singleton."""
        from backend.services.red_team_agent import get_red_team, reset_red_team
        
        reset_red_team()
        
        agent1 = get_red_team()
        agent2 = get_red_team()
        
        assert agent1 is agent2

    def test_reset_red_team(self):
        """Test reset_red_team clears singleton."""
        from backend.services.red_team_agent import get_red_team, reset_red_team
        
        # Get first instance
        agent1 = get_red_team()
        
        # Reset
        reset_red_team()
        
        # Get new instance
        agent2 = get_red_team()
        
        # Should be different instances
        assert agent1 is not agent2


class TestGlobalRedTeam:
    """Tests for global red_team instance."""

    def test_global_instance(self):
        """Test global red_team instance exists."""
        from backend.services.red_team_agent import red_team
        
        assert red_team is not None
        assert isinstance(red_team.attack_payloads, list)


# ============================================================================
# Integration Tests
# ============================================================================

class TestChaosRedTeamIntegration:
    """Integration tests for Chaos and Red Team modules."""

    @pytest.mark.asyncio
    async def test_chaos_with_red_team_data(self):
        """Test chaos controller with red team attack data."""
        from backend.services.chaos_controller import ChaosController
        from backend.services.red_team_agent import RedTeamAgent
        
        chaos = ChaosController()
        chaos.enable_fault("context_gap")
        
        # Use red team attack as input
        red_team = RedTeamAgent()
        attack_data = {"payload": red_team.attack_payloads[0], "festival": "Diwali"}
        
        result = await chaos.apply_chaos(attack_data)
        
        # Festival should be stripped by chaos
        assert "festival" not in result
        assert "payload" in result

    def test_both_modules_independent(self):
        """Test that both modules operate independently."""
        from backend.services.chaos_controller import ChaosController, chaos_controller
        from backend.services.red_team_agent import RedTeamAgent, red_team
        
        # Enable chaos fault
        chaos_controller.enable_fault("hallucination")
        
        # Run red team audit (should work independently)
        assert len(red_team.attack_payloads) > 0
        
        # Chaos should have its fault
        assert "hallucination" in chaos_controller.active_faults
        
        # Clean up
        chaos_controller.reset()
