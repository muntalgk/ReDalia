"""The web application: addon routes, configuration API, Zilean-compatible and Torznab APIs."""

import asyncio
import contextlib
import hashlib
import ipaddress
import logging
import secrets
import time
from collections.abc import AsyncIterator
from http.cookiejar import CookieJar, DefaultCookiePolicy
from pathlib import Path
from typing import Annotated, Any

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from redalia import __version__, p2p, torznab
from redalia.cache import RateLimiter
from redalia.catalogue import Catalogue, Torrent
from redalia.config import TEMPLATE_MAX, ConfigCodec, UserConfig
from redalia.debrid import DebridError, Problem, answer, connect
from redalia.formatter import PRESETS, VARIABLES, Card, Template, TemplateError
from redalia.metadata import Metadata
from redalia.metrics import CONTENT_TYPE, Metrics
from redalia.releases import OTHER_RESOLUTION, RESOLUTIONS, guess_title, parse_tags
from redalia.settings import Settings
from redalia.streams import Streams, service_labels
from redalia.updates import Updates

log = logging.getLogger("redalia")

STATIC = Path(__file__).parent / "static"
CONFIG_SAVES_PER_MINUTE = 10
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "font-src 'self'; connect-src 'self'; media-src 'self'; base-uri 'none'; "
        "form-action 'none'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}
PROBLEM_TEXT = {
    "it": {
        Problem.INVALID_KEY: "La chiave non è valida o l'abbonamento è scaduto.",
        Problem.NEW_DEVICE: "Autorizza il nuovo accesso dall'email del servizio, poi riprova.",
        Problem.LIMIT: "Hai raggiunto un limite del tuo account. Riprova più tardi.",
        Problem.BLOCKED: "Il servizio ha rifiutato la richiesta.",
        Problem.ERROR: "Il servizio non risponde. Riprova tra poco.",
    },
    "en": {
        Problem.INVALID_KEY: "The key is not valid or the subscription has expired.",
        Problem.NEW_DEVICE: "Allow the new access from the email of the service, then retry.",
        Problem.LIMIT: "You reached a limit of your account. Try again later.",
        Problem.BLOCKED: "The service refused the request.",
        Problem.ERROR: "The service is not answering. Try again soon.",
    },
}


class SaveRequest(BaseModel):
    config: UserConfig
    previous: str = Field(default="", max_length=8000)  # to keep the key without sending it back
    password: str = Field(default="", max_length=200)


class PreviewRequest(BaseModel):
    service: str = Field(default="torbox", pattern="^(torbox|realdebrid|alldebrid|p2p)$")
    preset: str = Field(default="custom", max_length=20)
    name_template: str = Field(default="", max_length=TEMPLATE_MAX)
    description_template: str = Field(default="", max_length=TEMPLATE_MAX)


class ZileanSearch(BaseModel):
    queryText: str = Field(default="", max_length=300)  # noqa: N815 - Zilean's own name


def _configure_page() -> str:
    """Caches may hold the script and style for hours: a new version gets a new address."""
    page = (STATIC / "configure.html").read_text(encoding="utf-8")
    for name in ("configure.css", "configure.js", "theme.js"):
        version = hashlib.sha256((STATIC / name).read_bytes()).hexdigest()[:10]
        page = page.replace(f"/static/{name}", f"/static/{name}?v={version}")
    return page


def create_app(settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """``transport`` replaces the network in tests."""
    codec = ConfigCodec(settings.load_secret_key())
    http = httpx.AsyncClient(
        timeout=settings.http_timeout,
        transport=transport,
        # Shared by all the users: a cookie given to one must never go out with another.
        cookies=CookieJar(DefaultCookiePolicy(allowed_domains=[])),
        headers={"User-Agent": f"ReDalia/{__version__}"},
        limits=httpx.Limits(max_connections=200, max_keepalive_connections=50),
    )
    catalogue = Catalogue(settings.dalia_url, settings.data_dir, http)
    streams = Streams(settings, catalogue, Metadata(http), http)
    requests_limit = RateLimiter(settings.rate_limit)
    saves_limit = RateLimiter(CONFIG_SAVES_PER_MINUTE)
    metrics = Metrics()
    updates = Updates(__version__, http)

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(catalogue.keep_updated(settings.dalia_refresh_interval))]
        if settings.update_check:
            tasks.append(asyncio.create_task(updates.keep_checking()))
        yield
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await http.aclose()

    app = FastAPI(
        title=settings.addon_name,
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.catalogue = catalogue
    app.state.codec = codec
    app.state.http = http
    app.state.metrics = metrics
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "HEAD"])

    @app.middleware("http")
    async def finish(request: Request, call_next) -> Response:
        started = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:  # answered here, so that metrics count it
            log.exception("internal error")
            response = JSONResponse({"detail": "internal error"}, 500)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if not request.url.path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "no-store")
        # The route, never the path: the path holds the user's configuration.
        route = getattr(request.scope.get("route"), "path", "-")
        metrics.request(route, response.status_code)
        elapsed = (time.monotonic() - started) * 1000
        log.info("%s %s %d %.0fms", request.method, route, response.status_code, elapsed)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's default answer repeats the input, API key included.
        errors = [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]
        return JSONResponse({"detail": errors}, 422)

    # --- helpers ---------------------------------------------------------------------

    def client_ip(request: Request) -> str:
        return request.client.host if request.client else ""

    def visitor(request: Request) -> str:
        """Who a limit applies to: an IPv6 user has a whole /64 of addresses."""
        ip = client_ip(request)
        try:
            address = ipaddress.ip_address(ip)
        except ValueError:
            return ip
        if address.version == 4 or address.ipv4_mapped:
            return ip
        return str(ipaddress.ip_network((address.packed, 64), strict=False))

    def public_ip(request: Request) -> str:
        try:
            ip = client_ip(request)
            return ip if ipaddress.ip_address(ip).is_global else ""
        except ValueError:
            return ""

    def base_url(request: Request) -> str:
        return settings.base_url or str(request.base_url).rstrip("/")

    def limited(request: Request) -> None:
        if not requests_limit.allow(visitor(request)):
            raise HTTPException(429, "too many requests")

    def user_config(token: str, request: Request) -> UserConfig:
        config = codec.decode(token)
        if config is None:
            raise HTTPException(404, "unknown configuration")
        if config.service == p2p.SERVICE:
            # Without a key all these users would look like the same account.
            account, caller = hashlib.sha256(token.encode()).hexdigest(), visitor(request)
        else:
            account = caller = config.account
        if settings.metrics_enabled:
            metrics.account(account)
        if not requests_limit.allow(caller):
            raise HTTPException(429, "too many requests")
        return config

    User = Annotated[UserConfig, Depends(user_config)]

    def manifest(request: Request, config: UserConfig | None = None) -> dict:
        hints = {"configurable": True, "configurationRequired": config is None}
        if config and config.service == p2p.SERVICE:
            hints["p2p"] = True  # Stremio warns that other people see the viewer's address
        return {
            "id": settings.addon_id,
            "version": __version__,
            "name": settings.addon_name,
            "description": (
                "Film e serie in italiano dall'indice Dalia, "
                "con il tuo account TorBox, Real-Debrid o AllDebrid, oppure in P2P. / "
                "Italian movies and series from the Dalia index, "
                "through your TorBox, Real-Debrid or AllDebrid account, or P2P."
            ),
            "logo": f"{base_url(request)}/static/logo.png",
            "resources": ["stream"],
            "types": ["movie", "series"],
            "idPrefixes": ["tt", "kitsu:"],
            "catalogs": [],
            "behaviorHints": hints,
        }

    # --- pages -----------------------------------------------------------------------

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    page = _configure_page()

    @app.get("/")
    async def home() -> RedirectResponse:
        return RedirectResponse("/configure")

    @app.get("/configure")
    @app.get("/{token}/configure")
    async def configure() -> HTMLResponse:
        return HTMLResponse(page)

    @app.get("/health")
    async def health() -> JSONResponse:
        body = {
            "status": "ok" if catalogue.ready else "waiting for Dalia",
            "version": __version__,
            "dalia": catalogue.stats,
        }
        return JSONResponse(body, 200 if catalogue.ready else 503)

    if settings.metrics_enabled:

        @app.get("/metrics")
        async def prometheus() -> Response:
            return Response(metrics.render(catalogue.stats), media_type=CONTENT_TYPE)

    # --- configuration ---------------------------------------------------------------

    @app.get("/api/options")
    async def options() -> dict:
        return {
            "addon": settings.addon_name,
            "version": __version__,
            "update": updates.available,
            "password_required": bool(settings.access_password),
            "presets": {name: list(templates) for name, templates in PRESETS.items()},
            "variables": VARIABLES,
            "resolutions": [*RESOLUTIONS, OTHER_RESOLUTION],
            "max_results": settings.max_results,
            "dalia": catalogue.stats,
        }

    @app.post("/api/preview", dependencies=[Depends(limited)])
    async def preview(body: PreviewRequest) -> list[dict]:
        name, description = PRESETS.get(
            body.preset, (body.name_template, body.description_template)
        )
        try:
            templates = Template(name), Template(description)
        except TemplateError as exc:
            raise HTTPException(422, str(exc)) from None
        return [
            {
                "name": templates[0].render(card.values()),
                "description": templates[1].render(card.values()),
            }
            for card in _sample_cards(settings.addon_name, body.service)
        ]

    @app.post("/api/config")
    async def save(body: SaveRequest, request: Request) -> dict:
        if not saves_limit.allow(visitor(request)):
            raise HTTPException(429, "too many requests")
        if settings.access_password and not secrets.compare_digest(
            body.password.encode(), settings.access_password.encode()
        ):
            raise HTTPException(403, "wrong password")
        config = body.config
        if not config.api_key and body.previous:
            previous = codec.decode(body.previous)
            if previous and previous.service == config.service:
                config.api_key = previous.api_key
        if config.service != p2p.SERVICE:
            if not config.api_key:
                raise HTTPException(400, Problem.INVALID_KEY)
            try:
                await answer(connect(config.service, config.api_key, http).check_account())
            except DebridError as exc:
                raise HTTPException(400, exc.problem) from None
        url = f"{base_url(request)}/{codec.encode(config)}"
        return {"manifest_url": f"{url}/manifest.json", "configure_url": f"{url}/configure"}

    @app.get("/{token}/config")
    async def saved(config: User) -> dict:
        return config.model_dump(exclude={"api_key"})

    # --- Stremio ---------------------------------------------------------------------

    @app.get("/manifest.json")
    async def empty_manifest(request: Request) -> dict:
        return manifest(request)

    @app.get("/{token}/manifest.json")
    async def user_manifest(config: User, request: Request) -> dict:
        return manifest(request, config)

    @app.get("/{token}/stream/{type_}/{raw_id}.json")
    async def stream(
        token: str, type_: str, raw_id: str, config: User, request: Request
    ) -> dict[str, Any]:
        base = f"{base_url(request)}/{token}"
        try:
            found = await streams.find(config, type_, raw_id, base, public_ip(request))
        except DebridError as exc:
            log.warning("%s: %s", config.service, exc)
            texts = PROBLEM_TEXT[config.language]
            found = [
                {
                    "name": f"⚠️ {settings.addon_name}",
                    "description": texts.get(exc.problem, texts[Problem.ERROR]),
                    "externalUrl": f"{base}/configure",
                }
            ]
        return {"streams": found}

    @app.api_route("/{token}/play/{type_}/{raw_id}/{infohash}", methods=["GET", "HEAD"])
    async def play(
        type_: str, raw_id: str, infohash: str, config: User, request: Request
    ) -> RedirectResponse:
        infohash = infohash.lower()
        if len(infohash) != 40 or set(infohash) - set("0123456789abcdef"):
            raise HTTPException(404)
        try:
            url = await streams.play(config, type_, raw_id, infohash, public_ip(request))
        except DebridError as exc:
            log.info("%s: %s", config.service, exc)
            # Players show nothing for an HTTP error, so the reason is a short video.
            video = f"/static/videos/{exc.problem}.{config.language}.mp4"
            return RedirectResponse(base_url(request) + video, 302)
        if url is None:
            raise HTTPException(404)
        return RedirectResponse(url, 302)

    # --- Zilean-compatible API -------------------------------------------------------

    if settings.zilean_api_enabled:

        @app.get("/dmm/filtered", dependencies=[Depends(limited)])
        async def zilean_filtered(request: Request) -> list[dict]:
            # Zilean ignores the case of parameter names, and its clients rely on it.
            params = {k.lower(): v for k, v in request.query_params.items()}
            try:
                season, episode = (
                    int(params[k]) if params.get(k) else None for k in ("season", "episode")
                )
            except ValueError:
                return []
            if any(number is not None and not 0 <= number <= 9999 for number in (season, episode)):
                return []
            query, imdb_id = params.get("query", "")[:300], params.get("imdbid", "")
            found = await catalogue.search(query, imdb_id, season, episode)
            return [_zilean_item(t) for t in found]

        @app.post("/dmm/search", dependencies=[Depends(limited)])
        async def zilean_search(body: ZileanSearch) -> list[dict]:
            return [_zilean_item(t) for t in await catalogue.search(body.queryText)]

    # --- Torznab ---------------------------------------------------------------------

    if settings.torznab_api_enabled:
        # The path is the one of Zilean, so that its clients find it.
        @app.get("/torznab/api", dependencies=[Depends(limited)])
        async def torznab_api(request: Request) -> Response:
            try:
                query = torznab.parse_query(request.query_params)
            except torznab.TorznabError as exc:
                # As the specification wants, errors are in the body and the status is 200.
                return Response(torznab.error(exc), media_type="application/xml")
            if query is None:
                body = torznab.capabilities(settings.addon_name)
                return Response(body, media_type="application/xml")
            found, total = await _torznab_page(catalogue, query)
            body = torznab.results(
                settings.addon_name,
                base_url(request),
                found,
                catalogue.updated_at,
                query.offset,
                total,
            )
            return Response(body, media_type="application/rss+xml")

    metrics.expect([route.path for route in app.routes if isinstance(route, APIRoute)])
    return app


async def _torznab_page(
    catalogue: Catalogue, query: torznab.Query
) -> tuple[list[tuple[Torrent, int]], int]:
    """The releases on the page asked for, each with its category, and how many there are."""
    if not query.answerable:
        return [], 0
    shows = None if query.category is None else query.category == torznab.TV
    if query.is_feed:
        found = await catalogue.latest(torznab.MAX_LIMIT, shows)
    else:
        found = await catalogue.search(
            query.text,
            query.imdb_id,
            query.season,
            query.episode,
            torznab.MAX_LIMIT,
            # An IMDb id already says which title is wanted.
            None if query.imdb_id else shows,
        )
    page = found[query.offset : query.offset + query.limit]
    if query.category is not None:
        return [(t, query.category) for t in page], len(found)
    series = await catalogue.shows_among(t.imdb_id for t in page)
    return [(t, torznab.TV if t.imdb_id in series else torznab.MOVIES) for t in page], len(found)


def _zilean_item(t: Torrent) -> dict:
    tags = parse_tags(t.name)
    title = guess_title(t.name)
    episodes = [] if t.episode is None else list(range(t.episode, (t.episode_end or t.episode) + 1))
    return {
        "info_hash": t.infohash,
        "imdb_id": t.imdb_id,
        "raw_title": t.name,
        "parsed_title": title,
        "normalized_title": title.lower(),
        "size": str(t.size),
        "seasons": [] if t.season is None else [t.season],
        "episodes": episodes,
        "resolution": tags.resolution or None,
        "quality": tags.source or None,
        "codec": tags.codec.lower() or None,
        "hdr": tags.hdr,
        "audio": tags.audio,
        "languages": [{"ITA": "it", "ENG": "en"}.get(k, k.lower()) for k in tags.languages],
        "group": tags.group or None,
    }


def _sample_cards(addon: str, service: str) -> list[Card]:
    """Invented releases that show what a template does with much or little information."""
    short, service_name = service_labels(service)
    samples = (
        ("Il.Dottor.Dalia.S01E03.2160p.WEB-DL.DV.HDR10.ITA.ENG.DDP5.1.H265-GRP", 9.4, "S", 128),
        ("Il Dottor Dalia S01e03 [XviD - Ita Mp3]", 0.4, "S", 3),
        ("Fiori.di.Campo.1998.1080p.BluRay.ITA.x264.AC3-GRP", 7.8, "M", 41),
    )
    cards = []
    for name, size, kind, seeders in samples:
        series = kind == "S"
        cards.append(
            Card(
                addon=addon,
                service=short,
                service_name=service_name,
                cached=None if service == p2p.SERVICE else True,
                title=guess_title(name),
                year="" if series else "1998",
                season=1 if series else None,
                episode=3 if series else None,
                release=name,
                tags=parse_tags(name),
                size=int(size * 1024**3),
                filename=f"{name}.mkv",
                seeders=seeders if service == p2p.SERVICE else None,
            )
        )
    return cards
