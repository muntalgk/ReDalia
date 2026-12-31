"""Debrid services behind one small interface."""

import httpx

from redalia.debrid.alldebrid import AllDebrid
from redalia.debrid.base import Availability, Debrid, DebridError, Problem, Wanted, answer
from redalia.debrid.realdebrid import RealDebrid
from redalia.debrid.torbox import TorBox

SERVICES: dict[str, type[Debrid]] = {
    "torbox": TorBox,
    "realdebrid": RealDebrid,
    "alldebrid": AllDebrid,
}


def connect(service: str, api_key: str, http: httpx.AsyncClient, ip: str = "") -> Debrid:
    return SERVICES[service](api_key, http, ip)


__all__ = [
    "SERVICES",
    "Availability",
    "Debrid",
    "DebridError",
    "Problem",
    "Wanted",
    "answer",
    "connect",
]
