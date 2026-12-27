import asyncio
import struct
import time

import pytest

from redalia import seeders

A, B = "a" * 40, "b" * 40


class FakeTracker(asyncio.DatagramProtocol):
    def __init__(self, counts, refuse=False):
        self.counts, self.refuse, self.packets = counts, refuse, 0

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        action, transaction = struct.unpack(">I", data[8:12])[0], data[12:16]
        if action == 0:
            answer = struct.pack(">I", 0) + transaction + b"conn-id!"
        elif self.refuse:
            answer = struct.pack(">I", 3) + transaction + b"no scrape here"
        else:
            assert data[:8] == b"conn-id!"
            self.packets += 1
            hashes = [data[i : i + 20].hex() for i in range(16, len(data), 20)]
            answer = struct.pack(">I", 2) + transaction
            answer += b"".join(struct.pack(">III", self.counts.get(h, 0), 9, 9) for h in hashes)
        self.transport.sendto(b"\0" * 8 + b"of someone else", addr)
        self.transport.sendto(answer, addr)


def ask(trackers, infohashes):
    async def run():
        loop, urls, open_ = asyncio.get_running_loop(), [], []
        for tracker in trackers:
            if isinstance(tracker, str):
                urls.append(tracker)
                continue
            transport, _ = await loop.create_datagram_endpoint(
                lambda t=tracker: t, local_addr=("127.0.0.1", 0)
            )
            open_.append(transport)
            urls.append(f"udp://127.0.0.1:{transport.get_extra_info('sockname')[1]}/announce")
        try:
            return await seeders.count(urls, infohashes)
        finally:
            for transport in open_:
                transport.close()

    return asyncio.run(run())


def test_the_highest_count_wins():
    assert ask([FakeTracker({A: 3}), FakeTracker({A: 12, B: 1})], [A, B]) == {A: 12, B: 1}


def test_nobody_known_is_zero_and_no_answer_is_nothing():
    assert ask([FakeTracker({})], [A]) == {A: 0}
    assert ask([FakeTracker({}, refuse=True)], [A]) == {}
    assert ask([], [A]) == {}


def test_long_lists_take_more_packets():
    tracker, many = (
        FakeTracker({f"{n:040x}": n for n in range(100)}),
        [f"{n:040x}" for n in range(100)],
    )
    assert ask([tracker], many) == {h: n for n, h in enumerate(many)}
    assert tracker.packets == 2


@pytest.mark.parametrize("bad", ["udp://127.0.0.1:9/announce", "udp://tracker.invalid:1/announce"])
def test_a_tracker_that_does_not_answer_does_not_stop_the_others(bad, monkeypatch):
    monkeypatch.setattr(seeders, "TIMEOUT", 0.3)
    started = time.monotonic()
    assert ask([bad, FakeTracker({A: 5})], [A]) == {A: 5}
    assert time.monotonic() - started < 2
