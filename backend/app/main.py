"""Read-only API over the two quant apps' output files, plus the built React app."""
from __future__ import annotations

import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .services import findings, today
from .sources import kr, systemd, us
from .util import now_kst, scrub_home, ttl_cache

_docs = os.getenv("QD_API_DOCS") == "1"  # off by default: the dashboard may be reachable from the internet
app = FastAPI(
    title="Quant Dashboard API",
    version="0.1.0",
    docs_url="/api/docs" if _docs else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if _docs else None,
)


@app.middleware("http")
async def _no_index(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    resp = await call_next(request)
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    return resp

ttl = settings.cache_ttl_seconds


def _cached(fn: Callable[[], Any]) -> Callable[[], Any]:
    return ttl_cache(ttl)(lambda: scrub_home(fn()))


overview = _cached(findings.build)
us_bundle = _cached(lambda: {
    "champion": us.champion_forward(),
    "alignment": us.alignment(),
    "ranking": us.latest_ranking(),
    "picks": {**us.champion_picks(), "telegram_enabled": systemd.unit_enabled("phoenix-champion-telegram.timer")},
    "shadow": us.shadow_portfolio(),
    "challengers": us.challengers(),
    "h10": us.h10(),
    "collector": us.collector(),
    "kill_switch": us.kill_switch(),
})
kr_bundle = _cached(lambda: {
    "etf": kr.etf_shadow(),
    "paper": kr.pre_breakout_paper(),
    "screening": kr.screening(),
    "surge": kr.surge_gate(),
    "h7": kr.h7(),
    "research": kr.research_verdicts(),
})
today_bundle = _cached(lambda: today.build(overview()["validation"]))
system_bundle = _cached(lambda: {"units": systemd.units()})


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "time": now_kst().isoformat(timespec="seconds")}


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    return overview()


@app.get("/api/us")
def get_us() -> dict[str, Any]:
    return us_bundle()


@app.get("/api/kr")
def get_kr() -> dict[str, Any]:
    return kr_bundle()


@app.get("/api/today")
def get_today() -> dict[str, Any]:
    return today_bundle()


@app.get("/api/briefing")
def get_briefing() -> dict[str, Any]:
    from .util import file_info, read_json

    data = read_json(settings.briefing_path)
    if not data:
        raise HTTPException(503, "briefing not built yet: run `python -m app.jobs.briefing`")
    ai = read_json(settings.briefing_path.parent / "ai_brief.json")
    return scrub_home({**data, "ai": ai, "file": file_info(settings.briefing_path)})


@app.get("/api/system")
def get_system() -> dict[str, Any]:
    return system_bundle()


# --- frontend (built by `npm run build`); SPA fallback for client-side routes ---
dist: Path = settings.frontend_dist
if (dist / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")


@app.get("/robots.txt", include_in_schema=False)
def robots() -> PlainTextResponse:
    return PlainTextResponse("User-agent: *\nDisallow: /\n")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str) -> FileResponse:
    if full_path.startswith("api/"):
        raise HTTPException(404)
    candidate = (dist / full_path).resolve()
    if full_path and candidate.is_file() and dist.resolve() in candidate.parents:
        return FileResponse(candidate)
    index = dist / "index.html"
    if not index.is_file():
        raise HTTPException(503, "frontend not built: run `npm run build` in frontend/")
    return FileResponse(index)
