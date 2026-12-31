import asyncio

from redalia import cache
from redalia.cache import TTLCache


def test_expired_items_are_dropped(monkeypatch):
    now = 0.0
    monkeypatch.setattr(cache.time, "monotonic", lambda: now)

    async def value():
        return "value"

    async def run():
        nonlocal now
        items = TTLCache(ttl=10)
        for key in range(5):
            await items.get(key, value)
        now = 5.0
        await items.get("later", value)
        now = 11.0
        await items.get("new", value)
        assert list(items._items) == ["later", "new"]

    asyncio.run(run())


def test_never_more_than_the_maximum():
    async def value():
        return "value"

    async def run():
        items = TTLCache(ttl=10, max_items=3)
        for key in range(5):
            await items.get(key, value)
        assert list(items._items) == [2, 3, 4]

    asyncio.run(run())
