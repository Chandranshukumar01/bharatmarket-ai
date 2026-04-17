import pytest
import anyio
import asyncio
import uuid
from backend.services.prediction_cache import cached, semantic_prediction_cache


@pytest.mark.anyio
async def test_prediction_cache_exact_hit():
    """Verify that exact key matches return from cache."""
    unique_prefix = f"test_exact_{uuid.uuid4().hex}"
    call_count = 0

    @cached(ttl=60, prefix=unique_prefix)
    async def get_data(festival, city):
        nonlocal call_count
        call_count += 1
        return {"data": f"{festival} in {city}"}

    # First call - miss
    res1 = await get_data("Diwali", "Jaipur")
    print(f"DEBUG TEST: res1 match_type={res1['match_type']}")
    assert res1["match_type"] == "miss", f"Expected miss, got {res1['match_type']}"
    assert call_count == 1

    # Second call - hit
    res2 = await get_data("Diwali", "Jaipur")
    print(f"DEBUG TEST: res2 match_type={res2['match_type']}")
    assert res2["match_type"] in [
        "exact",
        "semantic",
    ], f"Expected hit, got {res2['match_type']}"
    assert call_count == 1


@pytest.mark.anyio
async def test_prediction_cache_semantic_hit():
    """Verify that semantically similar queries hit the semantic cache."""
    semantic_prediction_cache.clear()
    unique_prefix = f"test_sem_{uuid.uuid4().hex}"
    call_count = 0

    @cached(ttl=60, prefix=unique_prefix, semantic_check=True)
    async def get_festival_data(festival, city):
        nonlocal call_count
        call_count += 1
        return {"festival": festival, "city": city}

    # First call - miss
    await get_festival_data("Diwali", "Jaipur")
    assert call_count == 1

    # Second call - semantic hit
    res2 = await get_festival_data("DIWALI", " jaipur")
    print(f"DEBUG TEST: semantic hit test res2 match_type={res2['match_type']}")
    assert (
        res2["match_type"] == "semantic"
    ), f"Expected semantic hit, got {res2['match_type']}"
    assert call_count == 1


@pytest.mark.anyio
async def test_prediction_cache_singleflight_coalescing():
    """Verify that multiple concurrent paraphrased requests are coalesced."""
    # Ensure fresh state
    semantic_prediction_cache.clear()
    unique_prefix = f"test_sf_{uuid.uuid4().hex}"
    call_count = 0

    @cached(ttl=60, prefix=unique_prefix, semantic_check=True)
    async def slow_compute(festival, city):
        nonlocal call_count
        call_count += 1
        await anyio.sleep(0.2)  # Longer sleep to ensure overlap
        return {"result": f"ok_{uuid.uuid4().hex[:4]}"}

    # Burst of 3 near-identical requests
    print(f"DEBUG TEST: Starting burst for {unique_prefix}")
    results = await asyncio.gather(
        slow_compute("Diwali", "Jaipur"),
        slow_compute("Diwali in", "Jaipur"),
        slow_compute("Diwali", "the Jaipur"),
    )

    print(f"DEBUG TEST: call_count after burst={call_count}")
    # All 3 should canonicalize to same key and result in exactly 1 computation
    assert call_count == 1, f"Expected 1 call, but got {call_count}"
    # All should have the SAME result from the single execution
    first_res = results[0]["result"]
    assert all(
        r["result"] == first_res for r in results
    ), "Results were not coalesced (different results found)"
