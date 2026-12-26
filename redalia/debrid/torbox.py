"""TorBox client. API reference: https://api.torbox.app/docs"""

from typing import Any

from redalia.debrid.base import Availability, Debrid, DebridError, Problem, Wanted
from redalia.episodes import File

_PROBLEMS = {
    "NO_AUTH": Problem.INVALID_KEY,
    "BAD_TOKEN": Problem.INVALID_KEY,
    "AUTH_ERROR": Problem.INVALID_KEY,
    "PLAN_RESTRICTED_FEATURE": Problem.INVALID_KEY,
    "DOWNLOAD_NOT_CACHED": Problem.NOT_CACHED,
    "DOWNLOAD_TOO_LARGE": Problem.LIMIT,
    "MONTHLY_LIMIT": Problem.LIMIT,
    "COOLDOWN_LIMIT": Problem.LIMIT,
    "ACTIVE_LIMIT": Problem.LIMIT,
    "RATE_LIMIT_EXCEEDED": Problem.LIMIT,
    "DAILY_BANDWIDTH_LIMIT_EXCEEDED": Problem.LIMIT,
    "ITEM_NOT_ALLOWED": Problem.BLOCKED,
}


class TorBox(Debrid):
    name = "TorBox"
    short = "TB"
    api = "https://api.torbox.app/v1/api"

    async def _call(self, method: str, path: str, **kwargs) -> Any:
        response = await self._send(method, path, **kwargs)
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            raise DebridError(Problem.ERROR, f"HTTP {response.status_code}")
        if response.is_error or not payload.get("success"):
            code = str(payload.get("error") or f"HTTP {response.status_code}")
            raise DebridError(_PROBLEMS.get(code, Problem.ERROR), code)
        return payload.get("data")

    async def check_account(self) -> None:
        user = await self._call("GET", "/user/me")
        if not user or not user.get("plan"):
            raise DebridError(Problem.INVALID_KEY, "free plan")

    async def availability(self, infohashes: list[str]) -> dict[str, Availability]:
        data = await self._call(
            "POST",
            "/torrents/checkcached",
            params={"format": "object", "list_files": "true"},
            json={"hashes": infohashes},
        )
        return {
            infohash.lower(): Availability(True, _files(entry))
            for infohash, entry in (data or {}).items()
            if entry
        }

    async def link(self, wanted: Wanted, add_uncached: bool) -> str:
        form = {
            "magnet": wanted.magnet,
            "add_only_if_cached": "false" if add_uncached else "true",
            "allow_zip": "false",
            "details": "true",
        }
        # (None, value) pairs make httpx send the fields as multipart, which TorBox wants
        fields = {key: (None, value) for key, value in form.items()}
        added = await self._call("POST", "/torrents/createtorrent", files=fields) or {}
        details = added.get("details") or {}
        torrent_id = added.get("torrent_id")
        if torrent_id and not details:
            details = await self._call("GET", "/torrents/myitem", params={"id": torrent_id}) or {}
        if not torrent_id or not details.get("download_present"):
            raise DebridError(Problem.DOWNLOADING)
        params = {
            "token": self._api_key,
            "torrent_id": torrent_id,
            "file_id": wanted.pick(_files(details)).id,
        }
        if self._ip:
            params["user_ip"] = self._ip
        url = await self._call("GET", "/torrents/requestdl", params=params)
        if not isinstance(url, str) or not url.startswith("https://"):
            raise DebridError(Problem.ERROR, "no link in the answer")
        return url


def _files(entry: dict) -> list[File]:
    return [
        File(f["id"], f.get("name") or f.get("short_name") or "", f.get("size") or 0)
        for f in entry.get("files") or []
        if f.get("id") is not None
    ]
