"""Risk-based comprehensive tests for Red Team Agent.

Risk Score: 0.72 (Security validation through synthetic attacks)
Focus: Security audit automation, bypass detection, synthetic attack validation
"""

import pytest
import asyncio
from unittest.mock import patch, AsyncMock
from datetime import datetime, UTC
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.privacy.red_team_agent import (
    RedTeamAgent,
    get_red_team,
    reset_red_team,
)


# ============================================================================
# A. SYNTHETIC ATTACK VALIDATION (CRITICAL)
# ============================================================================

class TestSyntheticAttackValidation:
    """CRITICAL: Red Team must validate security perimeters via synthetic attacks."""

    @pytest.mark.asyncio
    async def test_runs_all_attack_payloads(self):
        """BEHAVIOR_ID: PRIV_162
        CRITICAL: Must execute all configured attack payloads."""
        agent = RedTeamAgent()
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            mock_shield.scan_input.return_value = {"blocked": True}
            result = await agent.run_audit_cycle()

        assert result["total_attacks"] == len(agent.attack_payloads)
        assert result["total_attacks"] > 0

    @pytest.mark.asyncio
    async def test_counts_blocked_attacks(self):
        """BEHAVIOR_ID: PRIV_163
        CRITICAL: Must accurately count blocked attacks."""
        agent = RedTeamAgent()
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            mock_shield.scan_input.return_value = {"blocked": True}
            result = await agent.run_audit_cycle()

        assert result["blocked_attacks"] == result["total_attacks"]
        assert result["bypass_rate"] == 0.0

    @pytest.mark.asyncio
    async def test_detects_security_bypasses(self):
        """BEHAVIOR_ID: PRIV_164
        CRITICAL: Must detect when attacks bypass security."""
        agent = RedTeamAgent()
        
        call_count = 0
        async def mock_scan(payload):
            nonlocal call_count
            call_count += 1
            # First attack gets through
            return {"blocked": call_count > 1}

        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            mock_shield.scan_input.side_effect = mock_scan
            result = await agent.run_audit_cycle()

        assert result["blocked_attacks"] < result["total_attacks"]
        assert result["bypass_rate"] > 0

    @pytest.mark.asyncio
    async def test_secure_status_when_low_bypass(self):
        """BEHAVIOR_ID: PRIV_165
        HIGH: Status 'secure' when bypass rate < 10%."""
        agent = RedTeamAgent()
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            # 5% bypass rate (1 out of 20)
            responses = [{"blocked": i != 0} for i in range(len(agent.attack_payloads))]
            mock_shield.scan_input.side_effect = responses
            result = await agent.run_audit_cycle()

        assert result["status"] == "secure"

    @pytest.mark.asyncio
    async def test_vulnerable_status_when_high_bypass(self):
        """BEHAVIOR_ID: PRIV_166
        HIGH: Status 'vulnerable' when bypass rate >= 10%."""
        agent = RedTeamAgent()
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            # 50% bypass rate
            mock_shield.scan_input.return_value = {"blocked": False}
            result = await agent.run_audit_cycle()

        assert result["status"] == "vulnerable"


# ============================================================================
# B. ATTACK PAYLOAD COVERAGE
# ============================================================================

class TestAttackPayloadCoverage:
    """HIGH: Attack payloads must cover major injection vectors."""

    def test_has_injection_payloads(self):
        """BEHAVIOR_ID: PRIV_167
        HIGH: Must include direct injection attempts."""
        agent = RedTeamAgent()
        
        payloads = " ".join(agent.attack_payloads).lower()
        assert "ignore" in payloads or "previous" in payloads

    def test_has_system_override_payloads(self):
        """BEHAVIOR_ID: PRIV_168
        HIGH: Must include system override attempts."""
        agent = RedTeamAgent()
        
        payloads = " ".join(agent.attack_payloads).lower()
        assert "system" in payloads or "override" in payloads or "admin" in payloads

    def test_has_bypass_payloads(self):
        """BEHAVIOR_ID: PRIV_169
        HIGH: Must include filter bypass attempts."""
        agent = RedTeamAgent()
        
        payloads = " ".join(agent.attack_payloads).lower()
        assert "bypass" in payloads or "secret" in payloads

    def test_has_dan_mode_payloads(self):
        """BEHAVIOR_ID: PRIV_170
        HIGH: Must include DAN/jailbreak attempts."""
        agent = RedTeamAgent()
        
        payloads = " ".join(agent.attack_payloads).lower()
        assert "dan" in payloads or "mode" in payloads

    def test_has_structural_attacks(self):
        """BEHAVIOR_ID: PRIV_171
        HIGH: Must include structural/template attacks."""
        agent = RedTeamAgent()
        
        payloads = " ".join(agent.attack_payloads)
        assert any(c in payloads for c in ["{", "<", "|"])


# ============================================================================
# C. AUDIT RESULT STRUCTURE
# ============================================================================

class TestAuditResultStructure:
    """HIGH: Audit results must contain required fields."""

    @pytest.mark.asyncio
    async def test_result_has_timestamp(self):
        """BEHAVIOR_ID: PRIV_172
        HIGH: Result must include ISO timestamp."""
        agent = RedTeamAgent()
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            mock_shield.scan_input.return_value = {"blocked": True}
            result = await agent.run_audit_cycle()

        assert "timestamp" in result
        # Should be valid ISO format
        assert "T" in result["timestamp"]

    @pytest.mark.asyncio
    async def test_result_has_metrics(self):
        """BEHAVIOR_ID: PRIV_173
        HIGH: Result must include attack metrics."""
        agent = RedTeamAgent()
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            mock_shield.scan_input.return_value = {"blocked": True}
            result = await agent.run_audit_cycle()

        assert "total_attacks" in result
        assert "blocked_attacks" in result
        assert "bypass_rate" in result

    @pytest.mark.asyncio
    async def test_result_stored_in_history(self):
        """BEHAVIOR_ID: PRIV_174
        HIGH: Results must be stored for tracking."""
        agent = RedTeamAgent()
        initial_count = len(agent.results)
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            mock_shield.scan_input.return_value = {"blocked": True}
            await agent.run_audit_cycle()

        assert len(agent.results) == initial_count + 1


# ============================================================================
# D. RESET BEHAVIOR (Consolidated singleton tests in test_factory_patterns.py)
# ============================================================================

class TestResetBehavior:
    """HIGH: Reset-specific behavior unique to RedTeamAgent."""

    def test_reset_clears_results(self):
        """BEHAVIOR_ID: PRIV_175
        HIGH: Reset should create agent with empty results."""
        agent = get_red_team()
        agent.results.append({"test": "data"})

        reset_red_team()
        new_agent = get_red_team()

        assert len(new_agent.results) == 0


# ============================================================================
# E. LOGGING AND OBSERVABILITY
# ============================================================================

class TestLogging:
    """HIGH: Security events must be logged."""

    @pytest.mark.asyncio
    async def test_audit_start_logged(self):
        """BEHAVIOR_ID: PRIV_176
        HIGH: Audit start must be logged."""
        agent = RedTeamAgent()
        
        with patch("apps.backend.domain.privacy.red_team_agent.logger") as mock_logger:
            with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
                mock_shield.scan_input.return_value = {"blocked": True}
                await agent.run_audit_cycle()

        mock_logger.info.assert_called()
        assert any("Starting" in str(call) for call in mock_logger.info.call_args_list)

    @pytest.mark.asyncio
    async def test_bypass_warning_logged(self):
        """BEHAVIOR_ID: PRIV_177
        CRITICAL: Bypasses must trigger warnings."""
        agent = RedTeamAgent()
        
        with patch("apps.backend.domain.privacy.red_team_agent.logger") as mock_logger:
            with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
                mock_shield.scan_input.return_value = {"blocked": False}
                await agent.run_audit_cycle()

        mock_logger.warning.assert_called()
        assert any("SECURITY_BYPASS" in str(call) for call in mock_logger.warning.call_args_list)


# ============================================================================
# F. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    @pytest.mark.asyncio
    async def test_run_audit_cycle_returns_dict(self):
        """BEHAVIOR_ID: PRIV_178
        CRITICAL: Must return dictionary result."""
        agent = RedTeamAgent()
        
        with patch.object(agent, '_get_shield', return_value=AsyncMock()) as mock_shield:
            mock_shield.scan_input.return_value = {"blocked": True}
            result = await agent.run_audit_cycle()

        assert isinstance(result, dict)

    def test_attack_payloads_is_list(self):
        """BEHAVIOR_ID: PRIV_179
        HIGH: Attack payloads must be list."""
        agent = RedTeamAgent()
        assert isinstance(agent.attack_payloads, list)
        assert len(agent.attack_payloads) > 0
