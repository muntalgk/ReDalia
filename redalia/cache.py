"""Small in-memory helpers: a single-flight TTL cache and a rate limiter."""

import asyncio
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable


class TTLCache:
    """Remembers results for a while; callers asking for the same key share one call."""

    def __init__(self, ttl: float, max_items: int = 5000):
        self.ttl = ttl
        self.max_items = max_items
        self._items: OrderedDict[Hashable, tuple[float, asyncio.Future]] = OrderedDict()

    async def get[T](self, key: Hashable, load: Callable[[], Awaitable[T]]) -> T:
        item = self._items.get(key)
        if item and (not item[1].done() or time.monotonic() < item[0]):
            return await asyncio.shield(item[1])
        task = asyncio.ensure_future(load())
        self._items[key] = (time.monotonic() + self.ttl, task)
        self._items.move_to_end(key)
        self._make_room()

        def drop_failure(done: asyncio.Future) -> None:
            failed = done.cancelled() or done.exception() is not None
            if failed and self._items.get(key, (0, None))[1] is done:
                del self._items[key]

        task.add_done_callback(drop_failure)
        return await asyncio.shield(task)

    def _make_room(self) -> None:
        """Items are in order of expiry, so the ones to drop are all at the beginning."""
        now = time.monotonic()
        while self._items:
            expires, task = next(iter(self._items.values()))
            if len(self._items) <= self.max_items and not (task.done() and expires <= now):
                break
            self._items.popitem(last=False)

    def forget(self, key: Hashable) -> None:
        self._items.pop(key, None)


class RateLimiter:
    """Fixed one-minute windows, per key."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._window = 0
        self._hits: dict[Hashable, int] = {}

    def allow(self, key: Hashable) -> bool:
        if not self.per_minute:
            return True
        window = int(time.monotonic() // 60)
        if window != self._window:
            self._window, self._hits = window, {}
        self._hits[key] = self._hits.get(key, 0) + 1
        return self._hits[key] <= self.per_minute
