"""How many people share each release, asked to the trackers (BEP 15) when a list is shown."""

import asyncio
import os
import struct
from collections.abc import Iterable, Sequence
from urllib.parse import urlsplit

TIMEOUT = 1.0  # seconds: the list waits for this, and a tracker that is slower is left out
MAX_HASHES = 74  # in one packet, from the specification
PROTOCOL_ID = 0x41727101980
CONNECT, SCRAPE = 0, 2


async def count(trackers: Iterable[str], infohashes: Sequence[str]) -> dict[str, int]:
    """The highest number any tracker gives; empty when none answers.

    Zero means that no tracker knows a seeder: there may still be some on the DHT.
    """
    answers = await asyncio.gather(*(_ask(url, infohashes) for url in trackers))
    found: dict[str, int] = {}
    for answer in answers:
        for infohash, seeders in answer.items():
            found[infohash] = max(seeders, found.get(infohash, 0))
    return found


async def _ask(url: str, infohashes: Sequence[str]) -> dict[str, int]:
    address = urlsplit(url)
    found: dict[str, int] = {}
    transport = None
    try:
        async with asyncio.timeout(TIMEOUT):
            transport, tracker = await asyncio.get_running_loop().create_datagram_endpoint(
                _Tracker, remote_addr=(address.hostname, address.port)
            )
            connection = (await tracker.call(struct.pack(">Q", PROTOCOL_ID), CONNECT))[:8]
            for i in range(0, len(infohashes), MAX_HASHES):
                hashes = infohashes[i : i + MAX_HASHES]
                body = await tracker.call(connection, SCRAPE, bytes.fromhex("".join(hashes)))
                counts = struct.iter_unpack(">III", body[: len(body) // 12 * 12])
                found |= {h: seeders for h, (seeders, _, _) in zip(hashes, counts, strict=False)}
    except (OSError, ValueError):  # no answer in time, no such host, or not a tracker
        pass
    finally:
        if transport:
            transport.close()
    return found


class _Tracker(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self._transport: asyncio.DatagramTransport | None = None
        self._answers: asyncio.Queue[bytes | Exception] = asyncio.Queue()

    def connection_made(self, transport: asyncio.DatagramTransport) -> None:
        self._transport = transport

    def datagram_received(self, data: bytes, addr: object) -> None:
        self._answers.put_nowait(data)

    def error_received(self, exc: Exception) -> None:
        self._answers.put_nowait(exc)

    async def call(self, connection: bytes, action: int, body: bytes = b"") -> bytes:
        """Send a request and return what follows the header of its answer."""
        transaction = os.urandom(4)
        self._transport.sendto(connection + struct.pack(">I", action) + transaction + body)
        while True:
            answer = await self._answers.get()
            if isinstance(answer, Exception):
                raise answer
            if answer[4:8] == transaction:
                if answer[:4] != struct.pack(">I", action):
                    raise ValueError("the tracker refused")
                return answer[8:]
