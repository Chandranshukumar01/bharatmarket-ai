import pytest
import asyncio
from backend.utils.async_singleflight import AsyncSingleflight


@pytest.mark.asyncio
async def test_repro_sf():
    sf = AsyncSingleflight()
    count = 0

    async def op():
        nonlocal count
        count += 1
        await asyncio.sleep(0.1)
        return count

    tasks = [sf.do("test", op) for _ in range(10)]
    results = await asyncio.gather(*tasks)
    assert count == 1
    assert all(r == 1 for r in results)
