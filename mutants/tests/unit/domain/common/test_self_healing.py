"""Elite tests for SelfHealingManager - AIOps 2026 standard."""

import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime, timedelta

from backend.domain.common.self_healing import (
    ConfidenceMonitor,
    HierarchicalFallbackManager,
    SelfHealingManager,
    CircuitBreakerState,
    get_self_healing,
)


@pytest.fixture
def monitor():
    return ConfidenceMonitor(window_size=10)


@pytest.fixture
def fallback_manager():
    return HierarchicalFallbackManager()


@pytest.fixture
def sh_manager():
    sm = SelfHealingManager(check_interval=1)
    sm.RC_WINDOW = timedelta(seconds=1)
    return sm


@pytest.mark.unit
class TestConfidenceMonitor:
    def test_add_score_maintains_window(self, monitor):
        for i in range(15):
            monitor.add_score(1.0)
        assert len(monitor.scores) == 10

    def test_get_average_empty(self, monitor):
        assert monitor.get_average() == 1.0

    def test_get_average_calculated(self, monitor):
        monitor.add_score(0.8)
        monitor.add_score(0.6)
        assert monitor.get_average() == 0.7

    def test_is_degrading_false_if_few_scores(self, monitor):
        monitor.add_score(0.9)
        assert monitor.is_degrading() is False

    def test_is_degrading_true(self, monitor):
        for _ in range(5):
            monitor.add_score(0.9)
        for _ in range(5):
            monitor.add_score(0.7)  # 0.9 - 0.7 = 0.2 > 0.15 threshold
        assert monitor.is_degrading() is True

    def test_is_degrading_false_stable(self, monitor):
        for _ in range(10):
            monitor.add_score(0.8)
        assert monitor.is_degrading() is False

    def test_get_classification(self, monitor):
        assert monitor.get_classification(0.95) == "high"
        assert monitor.get_classification(0.80) == "medium"
        assert monitor.get_classification(0.60) == "low"
        assert monitor.get_classification(0.40) == "critical"


@pytest.mark.unit
class TestHierarchicalFallbackManager:
    def test_initial_state(self, fallback_manager):
        assert fallback_manager.current_level == 0
        assert fallback_manager.get_current_provider()["name"] == "primary"

    def test_report_success_closes_half_open(self, fallback_manager):
        fallback_manager.circuit_states["primary"] = CircuitBreakerState.HALF_OPEN
        fallback_manager.failure_counts["primary"] = 2
        fallback_manager.report_success("primary")
        assert fallback_manager.circuit_states["primary"] == CircuitBreakerState.CLOSED
        assert fallback_manager.failure_counts["primary"] == 1

    def test_report_failure_opens_circuit(self, fallback_manager):
        assert fallback_manager.report_failure("primary") is False
        assert fallback_manager.report_failure("primary") is False
        assert fallback_manager.report_failure("primary") is True
        assert fallback_manager.circuit_states["primary"] == CircuitBreakerState.OPEN

    def test_should_fallback_due_to_low_confidence(self, fallback_manager):
        assert fallback_manager.should_fallback(0.4) is True

    def test_should_fallback_due_to_open_circuit(self, fallback_manager):
        fallback_manager.circuit_states["primary"] = CircuitBreakerState.OPEN
        assert fallback_manager.should_fallback(0.9) is True

    def test_should_fallback_false_if_healthy(self, fallback_manager):
        assert fallback_manager.should_fallback(0.9) is False

    def test_fallback_succession(self, fallback_manager):
        prov1 = fallback_manager.fallback()
        assert prov1["name"] == "secondary"
        assert fallback_manager.current_level == 1

        prov2 = fallback_manager.fallback()
        assert prov2["name"] == "tertiary"

        prov3 = fallback_manager.fallback()
        assert prov3 is None

    def test_reset_circuit(self, fallback_manager):
        fallback_manager.circuit_states["primary"] = CircuitBreakerState.OPEN
        fallback_manager.current_level = 1
        fallback_manager.reset_circuit("primary")
        assert fallback_manager.circuit_states["primary"] == CircuitBreakerState.CLOSED
        assert fallback_manager.current_level == 0

    def test_get_status(self, fallback_manager):
        status = fallback_manager.get_status()
        assert "current_level" in status
        assert "circuit_states" in status


@pytest.mark.unit
class TestSelfHealingManager:
    def test_setup_default_policies(self, sh_manager):
        assert "database" in sh_manager.policies
        assert "redis" in sh_manager.policies
        assert "memory" in sh_manager.policies

    @pytest.mark.asyncio
    async def test_start_stop(self, sh_manager):
        assert sh_manager._running is False
        await sh_manager.start()
        assert sh_manager._running is True
        assert sh_manager._task is not None

        await sh_manager.stop()
        assert sh_manager._running is False
        assert sh_manager._task is None

        # Start again and stop without tasks to ensure safe edge cases
        await sh_manager.start()
        # Mock already running
        await sh_manager.start()
        await sh_manager.stop()

    @pytest.mark.asyncio
    async def test_check_database_healthy(self, sh_manager):
        with patch(
            "backend.domain.common.self_healing.get_async_session",
            return_value=AsyncMock(),
        ) as mock_get_sess:
            mock_sess = AsyncMock()
            mock_sess.__aenter__.return_value = mock_sess
            mock_get_sess.return_value = mock_sess

            sh_manager.failure_counts["database"] = 1
            await sh_manager._check_database()
            assert "database" not in sh_manager.failure_counts

    @pytest.mark.asyncio
    async def test_check_database_failure(self, sh_manager):
        # Patch the local name in the module
        with patch(
            "backend.domain.common.self_healing.get_async_session",
            side_effect=Exception("DB fail"),
        ):
            await sh_manager._check_database()
            assert sh_manager.failure_counts["database"] == 1

    @pytest.mark.asyncio
    async def test_check_redis_healthy(self, sh_manager):
        with patch(
            "backend.domain.common.self_healing.get_redis_client"
        ) as mock_get_redis:
            mock_client = AsyncMock()
            mock_get_redis.return_value = mock_client

            sh_manager.failure_counts["redis"] = 1
            await sh_manager._check_redis()
            assert "redis" not in sh_manager.failure_counts

    @pytest.mark.asyncio
    async def test_check_redis_failure(self, sh_manager):
        with patch(
            "backend.domain.common.self_healing.get_redis_client"
        ) as mock_get_redis:
            mock_client = AsyncMock()
            mock_client.ping.side_effect = Exception("Redis fail")
            mock_get_redis.return_value = mock_client

            await sh_manager._check_redis()
            assert sh_manager.failure_counts["redis"] == 1

    @pytest.mark.asyncio
    async def test_check_redis_exception(self, sh_manager):
        # Patch at source to handle local imports
        with patch(
            "backend.core.clients.get_redis_client", side_effect=Exception("Hard fail")
        ):
            await sh_manager._check_redis()

    @pytest.mark.asyncio
    async def test_check_memory_healthy(self, sh_manager):
        with patch("psutil.virtual_memory") as mock_mem:
            mock_mem.return_value.percent = 50.0
            sh_manager.failure_counts["memory"] = 1
            await sh_manager._check_memory()
            assert "memory" not in sh_manager.failure_counts

    @pytest.mark.asyncio
    async def test_check_memory_high(self, sh_manager):
        with patch("psutil.virtual_memory") as mock_mem:
            mock_mem.return_value.percent = 90.0
            sh_manager.heal_cooldown = timedelta(seconds=0)  # ready to heal
            with patch.object(sh_manager, "_heal_memory") as mock_heal:
                await sh_manager._check_memory()
                mock_heal.assert_called_once()

    @pytest.mark.asyncio
    async def test_check_lazy_services(self, sh_manager):
        from backend.core.common.lazy_loader import loader

        # Inject fake loaded and failed service
        loader._factories["fake_service"] = lambda: None
        loader._initialized.add("fake_service")
        loader._services["fake_service"] = (
            None  # Simulated missing/deleted service (failure)
        )

        await sh_manager._check_lazy_services()
        assert sh_manager.failure_counts.get("service:fake_service", 0) > 0

        # Cleanup
        loader._factories.pop("fake_service", None)
        loader._initialized.discard("fake_service")
        loader._services.pop("fake_service", None)

    @pytest.mark.asyncio
    async def test_handle_failure_cooldown(self, sh_manager):
        sh_manager.last_heal["test_svc"] = datetime.now()
        await sh_manager._handle_failure("test_svc", AsyncMock())
        assert sh_manager.failure_counts.get("test_svc", 0) == 0

    @pytest.mark.asyncio
    async def test_handle_failure_heals(self, sh_manager):
        mock_heal = AsyncMock()
        sh_manager.failure_threshold = 1
        with patch.object(sh_manager, "_persist_incident", AsyncMock()) as mock_persist:
            await sh_manager._handle_failure("test_svc", mock_heal)
            mock_heal.assert_called_once()
            mock_persist.assert_called_once_with("test_svc", "heal", True)
            assert sh_manager.failure_counts["test_svc"] == 0

    @pytest.mark.asyncio
    async def test_handle_failure_heal_fails(self, sh_manager):
        mock_heal = AsyncMock(side_effect=Exception("Heal fail"))
        sh_manager.failure_threshold = 1
        with patch.object(sh_manager, "_persist_incident", AsyncMock()) as mock_persist:
            await sh_manager._handle_failure("test_svc", mock_heal)
            mock_heal.assert_called_once()
            mock_persist.assert_called_once_with("test_svc", "heal", False, "Heal fail")

    @pytest.mark.asyncio
    async def test_persist_incident(self, sh_manager):
        # Patch at source for local imports
        with patch("backend.core.db.get_async_session") as mock_get_sess:
            mock_sess = AsyncMock()
            mock_sess.__aenter__.return_value = mock_sess
            mock_get_sess.return_value = mock_sess

            await sh_manager._persist_incident("db", "heal", True)
            mock_sess.add.assert_called()
            mock_sess.commit.assert_called()

    @pytest.mark.asyncio
    async def test_persist_incident_exception(self, sh_manager):
        with patch(
            "backend.core.db.get_async_session", side_effect=Exception("Sess fail")
        ):
            await sh_manager._persist_incident("db", "heal", True)

    @pytest.mark.asyncio
    async def test_heal_database(self, sh_manager):
        # Patch at source
        with patch("backend.core.db.get_async_engine") as mock_engine:
            mock_eng = AsyncMock()
            mock_engine.return_value = mock_eng
            await sh_manager._heal_database()
            mock_eng.dispose.assert_called()

    @pytest.mark.asyncio
    async def test_heal_database_exception(self, sh_manager):
        with patch(
            "backend.core.db.get_async_engine", side_effect=Exception("Eng fail")
        ):
            with pytest.raises(Exception):
                await sh_manager._heal_database()

    @pytest.mark.asyncio
    async def test_heal_redis(self, sh_manager):
        with patch("backend.core.clients.get_redis_client", return_value=AsyncMock()):
            with patch(
                "backend.core.clients.clear_redis_cache_global", new_callable=AsyncMock
            ) as mock_clear:
                await sh_manager._heal_redis()
                mock_clear.assert_called_once()

    @pytest.mark.asyncio
    async def test_heal_redis_exception(self, sh_manager):
        with patch(
            "backend.core.clients.get_redis_client", side_effect=Exception("R fail")
        ):
            with pytest.raises(Exception, match="R fail"):
                await sh_manager._heal_redis()

    @pytest.mark.asyncio
    async def test_heal_service(self, sh_manager):
        with patch("backend.core.common.lazy_loader.loader.reset") as mock_reset:
            await sh_manager._heal_service("some_svc")
            mock_reset.assert_called_once_with("some_svc")

    @pytest.mark.asyncio
    async def test_heal_service_exception(self, sh_manager):
        with patch(
            "backend.core.common.lazy_loader.loader.reset",
            side_effect=Exception("S Fail"),
        ):
            with pytest.raises(Exception):
                await sh_manager._heal_service("some_svc")

    @pytest.mark.asyncio
    async def test_heal_memory(self, sh_manager):
        from backend.core.common.lazy_loader import loader

        loader._initialized.add("dummy_svc")
        with patch.object(sh_manager, "_heal_redis", new_callable=AsyncMock) as mock_hr:
            with patch("backend.core.common.lazy_loader.loader.reset") as mock_reset:
                with patch("gc.collect") as mock_gc:
                    await sh_manager._heal_memory()
                    mock_hr.assert_called_once()
                    mock_reset.assert_called_with("dummy_svc")
                    mock_gc.assert_called_once()
        loader._initialized.discard("dummy_svc")

    @pytest.mark.asyncio
    async def test_analyze_root_causes(self, sh_manager):
        sh_manager.failure_counts["db"] = 1
        sh_manager.failure_counts["redis"] = 1
        await sh_manager._analyze_root_causes()

    @pytest.mark.asyncio
    async def test_heal_with_fallback(self, sh_manager):
        with patch.object(
            sh_manager, "_persist_incident", new_callable=AsyncMock
        ) as mock_persist:
            res = await sh_manager.heal_with_fallback("ml_service", 0.4)
            assert res is True
            mock_persist.assert_called()

    @pytest.mark.asyncio
    async def test_heal_with_fallback_no_fallback_avail(self, sh_manager):
        sh_manager.fallback_manager.current_level = 2  # At tertiary
        with patch.object(sh_manager, "_persist_incident", new_callable=AsyncMock):
            res = await sh_manager.heal_with_fallback("ml_service", 0.4)
            assert res is False

    @pytest.mark.asyncio
    async def test_heal_with_fallback_not_needed(self, sh_manager):
        res = await sh_manager.heal_with_fallback("ml_service", 0.9)
        assert res is True

    def test_record_confidence_degradation(self, sh_manager):
        # Case where it triggers degradation warning (line 555)
        for _ in range(5):
            sh_manager.record_confidence(0.9)
        for _ in range(5):
            sh_manager.record_confidence(0.6)
        sh_manager.record_confidence(0.5)

    def test_get_aiops_status(self, sh_manager):
        status = sh_manager.get_aiops_status()
        assert "confidence" in status
        assert "fallback" in status
        assert "thresholds" in status

    def test_reset_circuit_breaker(self, sh_manager):
        sh_manager.reset_circuit_breaker("primary")
        assert (
            sh_manager.fallback_manager.circuit_states["primary"]
            == CircuitBreakerState.CLOSED
        )

    def test_get_status(self, sh_manager):
        status = sh_manager.get_status()
        assert "running" in status
        assert "check_interval_seconds" in status
        assert "failure_counts" in status
        assert "last_heal_times" in status
        assert "threshold" in status
        assert "cooldown_minutes" in status

    @pytest.mark.asyncio
    async def test_run_security_audit(self, sh_manager):
        sh_manager.red_team = MagicMock()
        sh_manager.red_team.run_audit_cycle = AsyncMock(
            return_value={"status": "vulnerable", "bypass_rate": 0.5}
        )
        await sh_manager._run_security_audit()

        sh_manager.red_team.run_audit_cycle = AsyncMock(
            return_value={"status": "secure", "bypass_rate": 0.0}
        )
        await sh_manager._run_security_audit()

    @pytest.mark.asyncio
    async def test_report_prediction_feedback(self, sh_manager):
        sh_manager.drift_monitor = MagicMock()
        sh_manager.drift_monitor.detect_drift.return_value = {
            "drift_detected": True,
            "mae": 0.6,
        }
        with patch.object(sh_manager.fallback_manager, "fallback") as mock_fallback:
            await sh_manager.report_prediction_feedback(1.0, 2.0)
            mock_fallback.assert_called_once()

        sh_manager.drift_monitor.detect_drift.return_value = {
            "drift_detected": False,
            "mae": 0.1,
        }
        await sh_manager.report_prediction_feedback(1.0, 1.0)

    @pytest.mark.asyncio
    async def test_monitor_loop(self, sh_manager):
        # We want to test that it loops and catches exception
        sh_manager._running = True

        call_count = 0

        async def mock_check():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return
            if call_count == 2:
                raise Exception("Test error loop")
            if call_count == 3:
                raise asyncio.CancelledError()

        with patch.object(
            sh_manager, "_check_and_heal", new_callable=AsyncMock
        ) as mock_cah:
            mock_cah.side_effect = mock_check
            # The async sleep should be patched so we don't actually wait
            with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
                await sh_manager._monitor_loop()
                assert call_count == 3

    @pytest.mark.asyncio
    async def test_check_and_heal_with_audit(self, sh_manager):
        sh_manager.last_audit = datetime.now() - timedelta(hours=2)  # Force audit

        with patch.object(
            sh_manager, "_check_database", AsyncMock()
        ) as mock_db, patch.object(
            sh_manager, "_check_redis", AsyncMock()
        ) as mock_redis, patch.object(
            sh_manager, "_check_memory", AsyncMock()
        ) as mock_mem, patch.object(
            sh_manager, "_check_lazy_services", AsyncMock()
        ) as mock_lazy, patch.object(
            sh_manager, "_run_security_audit", AsyncMock()
        ) as mock_audit, patch.object(
            sh_manager, "_analyze_root_causes", AsyncMock()
        ) as mock_rca:
            await sh_manager._check_and_heal()

            mock_db.assert_called()
            mock_redis.assert_called()
            mock_mem.assert_called()
            mock_lazy.assert_called()
            mock_audit.assert_called()
            mock_rca.assert_called()

    @pytest.mark.asyncio
    async def test_check_database_outer_exception(self, sh_manager):
        # Trigger the outermost exception block (lines 353-354)
        # This occurs if something within the outer try fails.
        # We'll mock _handle_failure to raise.
        with patch.object(
            sh_manager, "_handle_failure", side_effect=Exception("Outer Fail")
        ):
            # We need is_healthy to be False to reach line 348
            with patch(
                "backend.domain.common.self_healing.get_async_session",
                side_effect=Exception("DB fail"),
            ):
                with pytest.raises(Exception, match="Outer Fail"):
                    await sh_manager._check_database()

    @pytest.mark.asyncio
    async def test_check_redis_outer_exception(self, sh_manager):
        # Trigger line 368
        with patch(
            "backend.domain.common.self_healing.get_redis_client",
            side_effect=Exception("Redis Outer Fail"),
        ):
            await sh_manager._check_redis()

    @pytest.mark.asyncio
    async def test_stop_with_cancellation(self, sh_manager):
        # To cover line 298
        # Create a mock that is actually awaitable
        async def mock_coro():
            await asyncio.sleep(100)

        task = asyncio.create_task(mock_coro())
        sh_manager._running = True
        sh_manager._task = task

        # Cancel it and stop
        await sh_manager.stop()
        assert sh_manager._task is None
        assert task.cancelled()

    @pytest.mark.asyncio
    async def test_check_database_truly_outer_fail(self, sh_manager):
        with patch.object(
            sh_manager, "_handle_failure", side_effect=Exception("Handle fail")
        ):
            with patch.object(
                sh_manager, "_clear_failure", side_effect=Exception("Clear fail")
            ):
                with pytest.raises(Exception, match="Handle fail"):
                    await sh_manager._check_database()


def test_get_self_healing():
    sm1 = get_self_healing()
    sm2 = get_self_healing()
    assert sm1 is sm2
