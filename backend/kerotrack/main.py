"""FastAPI app factory + lifespan.

Lifespan brings up the engine + schema + settings, the SchedulerService,
the SSE pubsub bus, and the live aiomqtt ingest task. The MQTT subscriber
sits idle if `mqtt.broker` is `localhost` and reconnects automatically
when settings change.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, nullcontext

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.sessions import SessionMiddleware

from kerotrack.api.auth_middleware import RequireAuthMiddleware
from kerotrack.api.csrf import CSRFMiddleware
from kerotrack.api.errors import install_error_handlers
from kerotrack.api.rate_limit import limiter
from kerotrack.logging_config import configure_logging
from kerotrack.api.routes.admin import router as admin_router
from kerotrack.api.routes.analysis import router as analysis_router
from kerotrack.api.routes.auth import router as auth_router
from kerotrack.api.routes.buying import router as buying_router
from kerotrack.api.routes.costs import router as costs_router
from kerotrack.api.routes.hdd import router as hdd_router
from kerotrack.api.routes.health import router as health_router
from kerotrack.api.routes.mqtt_feed import MqttFeedRing, router as mqtt_feed_router
from kerotrack.api.routes.readings import router as readings_router
from kerotrack.api.routes.refills import router as refills_router
from kerotrack.api.routes.settings import router as settings_router
from kerotrack.api.routes.status import router as status_router
from kerotrack.api.routes.stream import router as stream_router
from kerotrack.bootstrap import Bootstrap, get_bootstrap
from kerotrack.clock import local_now
from kerotrack.db import init_engine, session_factory
from kerotrack.db_migrate import ensure_schema
from kerotrack.ingest.mqtt import MqttIngest
from kerotrack.prices.service import PriceService
from kerotrack.pubsub.bus import PubSubBus
from kerotrack.quotes.store import best_recent
from kerotrack.scheduler.jobs import run_job
from kerotrack.scheduler.service import SchedulerService
from kerotrack.settings.seeds import migrate_default_values, seed_defaults
from kerotrack.settings.service import SettingsService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    boot = get_bootstrap()
    configure_logging(boot.log_level)
    engine = init_engine(boot.database_url)
    await ensure_schema(engine)
    sf = session_factory(engine)
    async with sf() as session:
        await seed_defaults(session)
        await migrate_default_values(session)
    settings_service = SettingsService(sf)
    pubsub = PubSubBus()
    feed = MqttFeedRing()

    async def quote_lookup() -> float | None:
        # Never let a quote-store problem break ingest: fall back to the index.
        try:
            row = await best_recent(sf, now=local_now())
            return row.ppl_effective if row is not None else None
        except Exception:  # noqa: BLE001
            logging.getLogger(__name__).exception("quote lookup failed")
            return None

    prices = PriceService(
        settings_service=settings_service,
        cache_path=boot.data_dir / "price_cache.json",
        quote_lookup=quote_lookup,
    )

    mqtt = MqttIngest(
        sf=sf,
        settings_service=settings_service,
        pubsub=pubsub,
        feed_ring=feed,
        price_provider=prices.current_ppl,
    )
    settings_service.on_change("mqtt.*", mqtt.reconnect)

    async def _runner(name: str):
        return await run_job(name, app_state=app.state)

    scheduler = SchedulerService(
        settings_service=settings_service, runner=_runner, timezone=boot.tz
    )

    app.state.bootstrap = boot
    app.state.engine = engine
    app.state.session_factory = sf
    app.state.settings_service = settings_service
    app.state.pubsub = pubsub
    app.state.publisher = mqtt.publisher
    app.state.mqtt = mqtt
    app.state.scheduler = scheduler
    app.state.mqtt_feed = feed
    app.state.prices = prices
    app.state.secret_key = boot.app_secret_key

    mcp_server = app.state.mcp_server
    mcp_running = mcp_server.session_manager.run() if mcp_server else nullcontext()

    await scheduler.start()
    mqtt_task = asyncio.create_task(mqtt.run())
    try:
        async with mcp_running:
            yield
    finally:
        scheduler.shutdown()
        mqtt.stop()
        try:
            await asyncio.wait_for(mqtt_task, timeout=5.0)
        except asyncio.TimeoutError:
            mqtt_task.cancel()
        await prices.aclose()
        await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="KeroTrack v2", version="0.0.0", lifespan=lifespan)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    install_error_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(settings_router)
    app.include_router(status_router)
    app.include_router(readings_router)
    app.include_router(analysis_router)
    app.include_router(buying_router)
    app.include_router(costs_router)
    app.include_router(refills_router)
    app.include_router(hdd_router)
    app.include_router(mqtt_feed_router)
    app.include_router(stream_router)
    app.include_router(admin_router)

    boot = get_bootstrap()
    secret_key = boot.require_secret()

    # Reverse-add — runtime order Session → RequireAuth → CSRF.
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(RequireAuthMiddleware)
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key,
        https_only=boot.session_cookie_secure,
        same_site="lax",
        session_cookie="kerotrack_session",
    )
    app.state.mcp_server = None
    if boot.mcp_token_file:
        _add_mcp(app, boot)
    return app


def _add_mcp(app: FastAPI, boot: Bootstrap) -> None:
    # Imported here so the MCP SDK is never loaded while MCP is off.
    from kerotrack.mcp.gate import McpGate
    from kerotrack.mcp.server import build_mcp_app, build_server
    from kerotrack.mcp.tokens import TokenStore

    server = build_server(app.state)
    app.state.mcp_server = server
    # Added last, so it runs outside the session, login and CSRF layers.
    app.add_middleware(
        McpGate,
        mcp_app=build_mcp_app(server, boot.mcp_allowed_hosts),
        store=TokenStore(boot.mcp_token_file, boot.mcp_server_name),
    )
