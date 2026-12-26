"""Anonymous totals for Prometheus: how much the instance is used, never by whom."""

import time
from collections import Counter

CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"
_DAY = 86400


class Metrics:
    def __init__(self) -> None:
        self._requests: Counter[tuple[str, int]] = Counter()
        self._seen: dict[str, float] = {}  # account hash -> last request, only in memory

    def expect(self, routes: list[str]) -> None:
        """Start from zero: Prometheus does not notice a counter that is born at one."""
        for route in routes:
            for status in (200, 302):
                self._requests[route, status] += 0

    def request(self, route: str, status: int) -> None:
        self._requests[route, status] += 1

    def account(self, account: str) -> None:
        self._seen[account] = time.monotonic()

    def render(self, dalia: dict) -> str:
        now = time.monotonic()
        self._seen = {a: seen for a, seen in self._seen.items() if now - seen < _DAY}
        lines = [
            "# HELP redalia_requests_total Requests by route and status, since the start.",
            "# TYPE redalia_requests_total counter",
            *(
                f'redalia_requests_total{{route="{route}",status="{status}"}} {count}'
                for (route, status), count in sorted(self._requests.items())
            ),
            "# HELP redalia_active_accounts Accounts that used the addon in the last 24 hours.",
            "# TYPE redalia_active_accounts gauge",
            f"redalia_active_accounts {len(self._seen)}",
            "# HELP redalia_dalia_torrents Torrents in the copy of Dalia.",
            "# TYPE redalia_dalia_torrents gauge",
            f"redalia_dalia_torrents {dalia.get('torrents', 0)}",
        ]
        return "\n".join(lines) + "\n"
