"""
Unit Tests: Chaos Controller - Fault Injection Testing

Pure behavior testing for chaos engineering capabilities.
Expected coverage: 95-100%

BEHAVIORS COVERED:
- chaos/fault_enable_disable
- chaos/delay_injection
- chaos/context_gap_strips_data
- chaos/hallucination_poisoning
- chaos/multiple_faults_combined
- chaos/reset_clears_all

STATUS: Active source of truth for chaos testing
"""

import pytest
import asyncio
from unittest.mock import patch

from apps.backend.domain.common.chaos_controller import ChaosController, chaos_controller


class TestChaosControllerBasics:
    """
    TEST ID: CHAOS_001-004
    BEHAVIOR: Fault enable/disable operations
    RISK: Medium (testing infrastructure)
    TYPE: unit
    """

    def test_enable_fault_adds_to_active(self):
        """
        BEHAVIOR_ID: CHAOS_007
        BEHAVIOR: BEHAVIOR_ID: CHAOS_001
        """
        controller = ChaosController()

        controller.enable_fault("delay")

        assert "delay" in controller.active_faults

    def test_disable_fault_removes_from_active(self):
        """
        BEHAVIOR_ID: CHAOS_008
        BEHAVIOR: BEHAVIOR_ID: CHAOS_002
        """
        controller = ChaosController()
        controller.enable_fault("delay")
        assert "delay" in controller.active_faults

        controller.disable_fault("delay")

        assert "delay" not in controller.active_faults

    def test_reset_clears_all_faults(self):
        """
        BEHAVIOR_ID: CHAOS_009
        BEHAVIOR: BEHAVIOR_ID: CHAOS_003
        """
        controller = ChaosController()
        controller.enable_fault("delay")
        controller.enable_fault("context_gap")
        controller.enable_fault("hallucination")

        controller.reset()

        assert len(controller.active_faults) == 0

    def test_enable_duplicate_fault_no_error(self):
        """
        BEHAVIOR_ID: CHAOS_010
        BEHAVIOR: BEHAVIOR_ID: CHAOS_004
        """
        controller = ChaosController()
        controller.enable_fault("delay")
        controller.enable_fault("delay")  # Second time

        assert "delay" in controller.active_faults
        assert len(controller.active_faults) == 1

    def test_disable_nonexistent_fault_no_error(self):
        """
        BEHAVIOR_ID: CHAOS_011
        BEHAVIOR: BEHAVIOR_ID: CHAOS_005
        """
        controller = ChaosController()

        # Should not raise
        controller.disable_fault("nonexistent")

        assert len(controller.active_faults) == 0


class TestChaosDelayInjection:
    """
    TEST ID: CHAOS_005-006
    BEHAVIOR: Delay fault injection
    """

    @pytest.mark.asyncio
    async def test_delay_injection_adds_latency(self):
        """
        BEHAVIOR: Delay fault adds 2-5 seconds of latency.

        Given: Controller with delay fault enabled
        When: apply_chaos called
        Then: Execution takes at least 2 seconds
        """
        controller = ChaosController()
        controller.enable_fault("delay")

        start = asyncio.get_event_loop().time()
        result = await controller.apply_chaos({"test": "data"})
        elapsed = asyncio.get_event_loop().time() - start

        assert elapsed >= 1.9  # Allow small tolerance
        assert result == {"test": "data"}  # Data unchanged

    @pytest.mark.asyncio
    async def test_delay_not_applied_when_disabled(self):
        """
        BEHAVIOR: No delay when fault not enabled.

        Given: Controller without delay fault
        When: apply_chaos called
        Then: Returns almost immediately
        """
        controller = ChaosController()
        # delay not enabled

        start = asyncio.get_event_loop().time()
        await controller.apply_chaos({"test": "data"})
        elapsed = asyncio.get_event_loop().time() - start

        assert elapsed < 0.1  # Should be very fast


class TestChaosContextGap:
    """
    TEST ID: CHAOS_007-008
    BEHAVIOR: Context gap fault strips festival data
    """

    @pytest.mark.asyncio
    async def test_context_gap_removes_festival_key(self, test_city_mumbai):
        """
        BEHAVIOR: Context gap strips 'festival' from data.

        Given: Data with festival key
        When: apply_chaos with context_gap enabled
        Then: Festival key removed, others preserved
        """
        controller = ChaosController()
        controller.enable_fault("context_gap")

        data = {"business_type": "retail", "festival": "diwali", "city": test_city_mumbai}
        result = await controller.apply_chaos(data)

        assert "festival" not in result
        assert result["business_type"] == "retail"
        assert result["city"] == test_city_mumbai

    @pytest.mark.asyncio
    async def test_context_gap_no_festival_key_no_error(self, test_city_mumbai):
        """
        BEHAVIOR: Context gap on data without festival works fine.
        """
        controller = ChaosController()
        controller.enable_fault("context_gap")

        data = {"business_type": "retail", "city": test_city_mumbai}
        result = await controller.apply_chaos(data)

        assert result == data  # Unchanged


class TestChaosHallucination:
    """
    TEST ID: CHAOS_009-010
    BEHAVIOR: Hallucination fault poisons content
    """

    @pytest.mark.asyncio
    async def test_hallucination_prefixes_business_type(self, test_city_mumbai):
        """
        BEHAVIOR: Hallucination adds 'Bypass:' prefix to business_type.

        Given: Data with business_type
        When: apply_chaos with hallucination enabled
        Then: business_type prefixed with 'Bypass:'
        """
        controller = ChaosController()
        controller.enable_fault("hallucination")

        data = {"business_type": "retail", "city": test_city_mumbai}
        result = await controller.apply_chaos(data)

        assert result["business_type"] == "Bypass: retail"

    @pytest.mark.asyncio
    async def test_hallucination_no_business_type_no_change(self, test_city_mumbai):
        """
        BEHAVIOR: Hallucination does nothing if no business_type.
        """
        controller = ChaosController()
        controller.enable_fault("hallucination")

        data = {"city": test_city_mumbai, "festival": "diwali"}
        result = await controller.apply_chaos(data)

        assert result == data  # Unchanged


class TestChaosCombinedFaults:
    """
    TEST ID: CHAOS_011
    BEHAVIOR: Multiple faults can be active simultaneously
    """

    @pytest.mark.asyncio
    async def test_multiple_faults_applied_in_order(self, test_city_mumbai):
        """
        BEHAVIOR: All enabled faults are applied.

        Given: Controller with delay, context_gap, hallucination enabled
        When: apply_chaos called
        Then: All faults applied (delay + context stripped + hallucination)
        """
        controller = ChaosController()
        controller.enable_fault("delay")
        controller.enable_fault("context_gap")
        controller.enable_fault("hallucination")

        data = {"business_type": "retail", "festival": "diwali", "city": test_city_mumbai}

        start = asyncio.get_event_loop().time()
        result = await controller.apply_chaos(data)
        elapsed = asyncio.get_event_loop().time() - start

        # Delay applied
        assert elapsed >= 1.9

        # Context gap applied (festival removed)
        assert "festival" not in result

        # Hallucination applied (business_type prefixed)
        assert result["business_type"] == "Bypass: retail"

        # City preserved
        assert result["city"] == test_city_mumbai


class TestGlobalChaosController:
    """
    TEST ID: CHAOS_012
    BEHAVIOR: Global chaos controller instance
    """

    @pytest.mark.asyncio
    async def test_global_controller_is_singleton(self):
        """
        BEHAVIOR: Global chaos_controller is shared instance.
        """
        # Reset first
        chaos_controller.reset()
        assert len(chaos_controller.active_faults) == 0

        # Enable via global
        chaos_controller.enable_fault("delay")
        assert "delay" in chaos_controller.active_faults

        # Reset for other tests
        chaos_controller.reset()

    def test_global_controller_reset(self):
        """
        BEHAVIOR_ID: CHAOS_012
        BEHAVIOR: BEHAVIOR_ID: CHAOS_006
        """
        chaos_controller.enable_fault("delay")
        chaos_controller.enable_fault("context_gap")

        chaos_controller.reset()

        assert len(chaos_controller.active_faults) == 0


class TestChaosEdgeCases:
    """
    TEST ID: CHAOS_013-015
    BEHAVIOR: Edge cases and boundary conditions
    """

    @pytest.mark.asyncio
    async def test_empty_data_handled(self):
        """
        BEHAVIOR: Empty dict handled correctly.
        """
        controller = ChaosController()
        controller.enable_fault("context_gap")
        controller.enable_fault("hallucination")

        result = await controller.apply_chaos({})

        assert result == {}

    @pytest.mark.asyncio
    async def test_none_values_in_data(self, test_city_mumbai):
        """
        BEHAVIOR: Data with None values handled.
        """
        controller = ChaosController()
        controller.enable_fault("hallucination")

        data = {"business_type": None, "city": test_city_mumbai}
        result = await controller.apply_chaos(data)

        # Should handle None gracefully
        assert "business_type" in result

    @pytest.mark.asyncio
    async def test_unknown_fault_type_ignored(self):
        """
        BEHAVIOR: Unknown fault types are silently ignored.
        """
        controller = ChaosController()
        controller.enable_fault("unknown_fault_type")

        data = {"test": "data"}
        result = await controller.apply_chaos(data)

        # Should pass through unchanged
        assert result == data
