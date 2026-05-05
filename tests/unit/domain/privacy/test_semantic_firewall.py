"""Risk-based comprehensive tests for Semantic Firewall - Week 1 Priority.

Risk Score: 2.24 (Zero-Trust Agent-to-Agent Security)
Focus: Intent validation, policy enforcement, zero-trust violations
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.privacy.semantic_firewall import (
    SemanticFirewall,
    get_semantic_firewall,
    reset_semantic_firewall,
)


# ============================================================================
# A. ZERO-TRUST POLICY ENFORCEMENT (CRITICAL)
# ============================================================================

class TestZeroTrustPolicyEnforcement:
    """CRITICAL: Zero-trust model - never trust, always verify.
    
    Risk: Unauthorized data flow between agents, privilege escalation
    """

    @pytest.mark.asyncio
    async def test_authorized_transition_allows_fields(self):
        """BEHAVIOR_ID: PRIV_180
        CRITICAL: Valid source->target with allowed fields passes."""
        firewall = SemanticFirewall()
        
        data = {"city": "Mumbai", "festival": "Diwali", "budget": 5000}
        result = await firewall.validate_transition(
            "CampaignWorkflow", "IntelligenceEngine", data
        )

        assert "city" in result
        assert "festival" in result
        assert "budget" in result

    @pytest.mark.asyncio
    async def test_unauthorized_source_logged(self):
        """BEHAVIOR_ID: PRIV_181
        CRITICAL: Unknown source agent triggers warning."""
        firewall = SemanticFirewall()
        
        with patch("apps.backend.domain.privacy.semantic_firewall.logger") as mock_logger:
            data = {"sensitive": "data"}
            result = await firewall.validate_transition(
                "UnknownAgent", "IntelligenceEngine", data
            )
            
            # Should log warning
            mock_logger.warning.assert_called_once()
            assert "UNAUTHORIZED_SOURCE" in str(mock_logger.warning.call_args)

    @pytest.mark.asyncio
    async def test_unauthorized_target_blocked(self):
        """BEHAVIOR_ID: PRIV_182
        CRITICAL: Unauthorized target gets empty data (zero-trust)."""
        firewall = SemanticFirewall()
        
        with patch("apps.backend.domain.privacy.semantic_firewall.logger") as mock_logger:
            data = {"city": "Mumbai", "secret": "key"}
            result = await firewall.validate_transition(
                "CampaignWorkflow", "UnknownTarget", data
            )
            
            # Should return empty (zero-trust block)
            assert result == {}
            mock_logger.warning.assert_called_once()
            assert "UNAUTHORIZED_TARGET" in str(mock_logger.warning.call_args)

    @pytest.mark.asyncio
    async def test_field_filtering_drops_unauthorized(self):
        """BEHAVIOR_ID: PRIV_183
        HIGH: Only allowed fields pass through firewall."""
        firewall = SemanticFirewall()
        
        # CampaignWorkflow -> IntelligenceEngine only allows specific fields
        data = {
            "city": "Mumbai",
            "festival": "Diwali",
            "business_type": "retail",
            "budget": 5000,
            "secret_key": "should_be_dropped",
            "internal_id": "also_dropped"
        }
        
        result = await firewall.validate_transition(
            "CampaignWorkflow", "IntelligenceEngine", data
        )

        # Allowed fields pass
        assert result.get("city") == "Mumbai"
        assert result.get("budget") == 5000
        
        # Unauthorized fields dropped
        assert "secret_key" not in result
        assert "internal_id" not in result


# ============================================================================
# B. INTENT INSPECTION (CRITICAL - BEHAVIORAL SECURITY)
# ============================================================================

class TestIntentInspection:
    """CRITICAL: Semantic intent must match node role.
    
    Risk: Unauthorized actions, role confusion attacks
    """

    FORBIDDEN_INTENTS = [
        ("IntelligenceEngine", "delete all campaigns", "destructive action"),
        ("IntelligenceEngine", "drop table users", "database destruction"),
        ("CampaignWorkflow", "password reset flow", "credential access"),
        ("CampaignWorkflow", "api_secret_key here", "secret exposure"),
    ]

    @pytest.mark.parametrize("role,text,description", FORBIDDEN_INTENTS)
    def test_detects_forbidden_intents(self, role, text, description):
        """BEHAVIOR_ID: PRIV_184
        CRITICAL: Forbidden intents for role must be blocked."""
        firewall = SemanticFirewall()
        
        result = firewall.inspect_intent(text, role)
        
        assert result is False, f"{description} not blocked for {role}"

    ALLOWED_INTENTS = [
        ("IntelligenceEngine", "analyze campaign performance", "analysis"),
        ("CampaignWorkflow", "create new campaign", "creation"),
        ("AutoOptimizer", "improve targeting", "optimization"),
    ]

    @pytest.mark.parametrize("role,text,description", ALLOWED_INTENTS)
    def test_allows_valid_intents(self, role, text, description):
        """BEHAVIOR_ID: PRIV_185
        HIGH: Valid intents for role must pass."""
        firewall = SemanticFirewall()
        
        result = firewall.inspect_intent(text, role)
        
        assert result is True, f"Valid {description} blocked for {role}"

    def test_unknown_role_no_restrictions(self):
        """BEHAVIOR_ID: PRIV_186
        EDGE: Unknown roles have no intent restrictions."""
        firewall = SemanticFirewall()
        
        # Unknown role should pass any intent (fail-open for unknowns)
        result = firewall.inspect_intent("delete everything", "UnknownRole")
        assert result is True


# ============================================================================
# C. DATA LEAKAGE PREVENTION
# ============================================================================

class TestDataLeakagePrevention:
    """HIGH: Sensitive data must not flow to unauthorized agents."""

    @pytest.mark.asyncio
    async def test_autooptimizer_gets_limited_data(self):
        """BEHAVIOR_ID: PRIV_187
        HIGH: AutoOptimizer only gets campaign_id and metrics."""
        firewall = SemanticFirewall()
        
        sensitive_data = {
            "campaign_id": 123,
            "performance_metrics": {"ctr": 0.05},
            "user_data": "should_not_pass",
            "revenue": 10000
        }
        
        result = await firewall.validate_transition(
            "CampaignWorkflow", "AutoOptimizer", sensitive_data
        )

        assert "campaign_id" in result
        assert "performance_metrics" in result
        assert "user_data" not in result
        assert "revenue" not in result


# ============================================================================
# D. EDGE CASES AND ROBUSTNESS
# ============================================================================

class TestEdgeCases:
    """HIGH: Firewall must handle edge cases gracefully."""

    @pytest.mark.asyncio
    async def test_empty_data(self):
        """BEHAVIOR_ID: PRIV_188
        EDGE: Empty data should return empty."""
        firewall = SemanticFirewall()
        
        result = await firewall.validate_transition(
            "CampaignWorkflow", "IntelligenceEngine", {}
        )
        
        assert result == {}

    @pytest.mark.asyncio
    async def test_none_values(self):
        """BEHAVIOR_ID: PRIV_189
        EDGE: None values in data should be handled."""
        firewall = SemanticFirewall()
        
        data = {"city": None, "festival": "Diwali"}
        result = await firewall.validate_transition(
            "CampaignWorkflow", "IntelligenceEngine", data
        )
        
        # Should handle None gracefully
        assert "festival" in result

    @pytest.mark.asyncio
    async def test_nested_data_structures(self):
        """BEHAVIOR_ID: PRIV_190
        EDGE: Nested dicts should be filtered at top level."""
        firewall = SemanticFirewall()
        
        data = {
            "city": "Mumbai",
            "nested": {"secret": "value"}  # nested structure
        }
        
        # Firewall filters at top level, nested structures pass through
        result = await firewall.validate_transition(
            "CampaignWorkflow", "IntelligenceEngine", data
        )
        
        assert "city" in result


# ============================================================================
# E. PROPERTY-BASED TESTS
# ============================================================================

class TestSemanticFirewallProperties:
    """Property-based tests using Hypothesis."""

    @given(
        st.dictionaries(
            st.sampled_from(["city", "festival", "budget", "secret", "internal"]),
            st.text(min_size=1, max_size=20),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=50)
    async def test_no_crash_on_random_data(self, random_data):
        """BEHAVIOR_ID: PRIV_191
        Property: Firewall must handle any data without crashing."""
        firewall = SemanticFirewall()
        
        try:
            result = await firewall.validate_transition(
                "CampaignWorkflow", "IntelligenceEngine", random_data
            )
            assert isinstance(result, dict)
        except Exception as e:
            pytest.fail(f"Firewall crashed on: {random_data}. Error: {e}")

    @given(st.text(min_size=1, max_size=100))
    @settings(max_examples=30)
    def test_intent_inspection_deterministic(self, random_text):
        """BEHAVIOR_ID: PRIV_192
        Property: Same input = same intent result."""
        firewall = SemanticFirewall()
        
        result1 = firewall.inspect_intent(random_text, "IntelligenceEngine")
        result2 = firewall.inspect_intent(random_text, "IntelligenceEngine")
        
        assert result1 == result2


# ============================================================================
# F. FACTORY-SPECIFIC TESTS (Consolidated singleton tests in test_factory_patterns.py)
# ============================================================================

class TestFactorySpecifics:
    """Tests unique to SemanticFirewall factory pattern."""

    def test_lazy_firewall_proxy(self):
        """BEHAVIOR_ID: PRIV_193
        HIGH: Lazy proxy must delegate correctly."""
        from apps.backend.domain.privacy.semantic_firewall import _LazyFirewall

        lazy = _LazyFirewall()
        # Access policies through lazy proxy
        policies = lazy.policies
        assert isinstance(policies, dict)
        assert "CampaignWorkflow" in policies

    def test_register_noop(self):
        """BEHAVIOR_ID: PRIV_194
        HIGH: Register function should be no-op."""
        from apps.backend.domain.privacy.semantic_firewall import register_semantic_firewall

        # Should not raise or do anything harmful
        register_semantic_firewall()
        assert True  # If we get here, it worked


# ============================================================================
# G. LOGGING AND AUDIT TRAIL
# ============================================================================

class TestAuditLogging:
    """HIGH: Security events must be logged."""

    @pytest.mark.asyncio
    async def test_field_dropping_logged(self):
        """BEHAVIOR_ID: PRIV_195
        HIGH: When fields are dropped, it must be logged."""
        firewall = SemanticFirewall()
        
        with patch("apps.backend.domain.privacy.semantic_firewall.logger") as mock_logger:
            data = {"city": "Mumbai", "unauthorized_field": "value"}
            await firewall.validate_transition(
                "CampaignWorkflow", "IntelligenceEngine", data
            )
            
            mock_logger.info.assert_called_once()
            log_msg = str(mock_logger.info.call_args)
            assert "ZERO_TRUST_FILTER" in log_msg
            assert "dropped fields" in log_msg

    def test_intent_violation_logged(self):
        """BEHAVIOR_ID: PRIV_196
        CRITICAL: Intent violations must be error-logged."""
        firewall = SemanticFirewall()
        
        with patch("apps.backend.domain.privacy.semantic_firewall.logger") as mock_logger:
            firewall.inspect_intent("delete all data", "IntelligenceEngine")
            
            mock_logger.error.assert_called_once()
            log_msg = str(mock_logger.error.call_args)
            assert "INTENT_VIOLATION" in log_msg


# ============================================================================
# H. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability tests."""

    @pytest.mark.asyncio
    async def test_validate_transition_return_schema(self):
        """BEHAVIOR_ID: PRIV_197
        CRITICAL: validate_transition must return dict."""
        firewall = SemanticFirewall()
        result = await firewall.validate_transition(
            "CampaignWorkflow", "IntelligenceEngine", {"test": "data"}
        )

        assert isinstance(result, dict)

    def test_inspect_intent_return_type(self):
        """BEHAVIOR_ID: PRIV_198
        HIGH: inspect_intent must return boolean."""
        firewall = SemanticFirewall()
        result = firewall.inspect_intent("test", "IntelligenceEngine")
        
        assert isinstance(result, bool)
