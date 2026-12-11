"""clue2app flows: the web catalog of the c2a CLI flows in this repo.

  /                          every flow: outcome, status, filter by status and area
  /flows/<id>                one flow: "Use this flow for your app" panel, then three tabs
                             (CLI commands / Run with showrun / Recorded run)
  /flows/<id>/flow.yaml      the flow file as it is in the repo
  /flows/<id>/cast           the replay (asciicast), when the flow has one
  /healthz                   health check
  /static/*                  css, js, logo

Flows are read from the repo once at startup (FLOWS_DIR, default: the repo root), so a flow
added to the repo appears after the next rebuild. Nothing is fetched at runtime; the only
third-party asset is asciinema-player, loaded by the browser from a pinned CDN URL.
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from . import render
from .catalog import AREAS, ID_RE, STATUS_LABELS, Catalog, load_catalog, slugify

SITE = Path(__file__).resolve().parent.parent  # site/
REPO_ROOT = SITE.parent

PLAYER_VERSION = "3.17.0"
PLAYER_BASE = f"https://cdn.jsdelivr.net/npm/asciinema-player@{PLAYER_VERSION}/dist/bundle/"
PLAYER_JS = {
    "url": PLAYER_BASE + "asciinema-player.min.js",
    "sri": "sha384-s55nTYAdrPwGWmKKQ1lCnoB8H9LbqmsXsqqqPAHK2+T5h9IfI2dTXTDXJcZnySJD",
}
PLAYER_CSS = {
    "url": PLAYER_BASE + "asciinema-player.css",
    "sri": "sha384-05cmIVRzN7mR7nmqajPpGPUPqJ5VyTAGHL1xJuiGWfhpWDp5hEfBk50kr21f3ILM",
}
DEFAULT_REPO_URL = "https://github.com/clue2solve/clue2app-flows"

# Only this origin and the pinned player path. 'wasm-unsafe-eval' lets the player compile its
# bundled terminal emulator (WebAssembly); it does not allow JavaScript eval.
CSP = "; ".join([
    "default-src 'none'",
    f"script-src 'self' {PLAYER_BASE} 'wasm-unsafe-eval'",
    f"style-src 'self' {PLAYER_BASE}",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "manifest-src 'self'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])
SECURITY_HEADERS = [
    (b"content-security-policy", CSP.encode()),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"x-frame-options", b"DENY"),
    (b"cross-origin-opener-policy", b"same-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), payment=(), usb=()"),
    (b"strict-transport-security", b"max-age=31536000"),
]

log = logging.getLogger("flowsite")


def _setup_logging() -> None:
    if not log.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter("%(levelname)s flowsite: %(message)s"))
        log.addHandler(h)
        log.setLevel(logging.INFO)


class SecurityHeaders:
    """Pure ASGI middleware: the same security headers on every response, errors included."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                names = {k.lower() for k, _ in message.get("headers", [])}
                extra = [(k, v) for k, v in SECURITY_HEADERS if k not in names]
                message["headers"] = list(message.get("headers", [])) + extra
            await send(message)

        await self.app(scope, receive, send_with_headers)


def _asset_version(static: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(static.rglob("*")):
        if p.is_file():
            h.update(p.name.encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:10]


def create_app(flows_dir: Optional[Path] = None, repo_url: Optional[str] = None) -> Starlette:
    _setup_logging()
    root = Path(flows_dir or os.environ.get("FLOWS_DIR") or REPO_ROOT).resolve()
    repo = (repo_url or os.environ.get("FLOWS_REPO_URL") or DEFAULT_REPO_URL).rstrip("/")
    catalog: Catalog = load_catalog(root)

    templates = Jinja2Templates(directory=str(SITE / "templates"))
    env = templates.env
    env.filters["tpl"] = lambda text, flow: render.template_html(text or "", flow.vars)
    env.globals.update(
        asset_v=_asset_version(SITE / "static"),
        status_labels=STATUS_LABELS,
        player_js=PLAYER_JS,
        player_css=PLAYER_CSS,
        repo_url=repo,
        render=render,
    )

    def page(request: Request, name: str, ctx: Dict[str, Any], status: int = 200) -> Response:
        resp = templates.TemplateResponse(request, name, ctx, status_code=status)
        resp.headers["cache-control"] = "public, max-age=300"
        return resp

    def get_flow(flow_id: str):
        if not ID_RE.match(flow_id):
            raise HTTPException(404)
        flow = catalog.get(flow_id)
        if flow is None:
            raise HTTPException(404)
        return flow

    async def index(request: Request) -> Response:
        status = request.query_params.get("status", "")
        area = request.query_params.get("area", "")
        flows = catalog.flows
        statuses = [s for s in ("recorded", "canned", "planned") if any(f.available and f.status == s for f in flows)]
        areas = [a for a in AREAS if any(f.available and f.area == a for f in flows)]
        areas += sorted({f.area for f in flows if f.available and f.area not in AREAS})
        area_names = {slugify(a): a for a in areas}
        if status not in statuses:
            status = ""
        if area not in area_names:
            area = ""
        shown = [
            f for f in flows
            if (not status or (f.available and f.status == status))
            and (not area or (f.available and f.area_slug == area))
        ]
        counts = {s: sum(1 for f in flows if f.available and f.status == s) for s in statuses}
        return page(request, "index.html", {
            "flows": shown,
            "total": len(flows),
            "statuses": statuses,
            "areas": [(slugify(a), a) for a in areas],
            "counts": counts,
            "status": status,
            "area": area,
        })

    async def flow_page(request: Request) -> Response:
        flow = get_flow(request.path_params["flow_id"])
        if not flow.available:
            return page(request, "unavailable.html", {"flow": flow}, status=503)
        # Lead with the replay when there is one: it's what people come to watch.
        default = "replay" if flow.cast else "commands"
        view = request.query_params.get("view", default)
        if view not in ("commands", "showrun", "replay"):
            view = default
        return page(request, "flow.html", {"flow": flow, "view": view})

    async def flow_yaml(request: Request) -> Response:
        flow = get_flow(request.path_params["flow_id"])
        if not flow.available:
            raise HTTPException(404)
        return Response(flow.yaml_text, media_type="text/plain; charset=utf-8", headers={
            "cache-control": "public, max-age=300",
            "content-disposition": f'inline; filename="{flow.yaml_file}"',
        })

    async def flow_cast(request: Request) -> Response:
        flow = get_flow(request.path_params["flow_id"])
        if not flow.available or not flow.cast_text:
            raise HTTPException(404)
        return Response(flow.cast_text, media_type="application/x-asciicast", headers={
            "cache-control": "public, max-age=300",
            "content-disposition": f'inline; filename="{flow.id}.cast"',
        })

    async def flows_root(request: Request) -> Response:
        return RedirectResponse("/", status_code=308)

    async def healthz(request: Request) -> Response:
        ok = catalog.available
        return JSONResponse({
            "ok": True,
            "flows": len(ok),
            "unavailable": len(catalog.flows) - len(ok),
            "replays": sum(1 for f in ok if f.cast),
        }, headers={"cache-control": "no-store"})

    async def not_found(request: Request, exc: Exception) -> Response:
        code = getattr(exc, "status_code", 404)
        if code != 404:
            return Response(status_code=code)
        if request.url.path.startswith("/static/"):
            return Response("Not found", status_code=404, media_type="text/plain")
        return page(request, "404.html", {}, status=404)

    async def server_error(request: Request, exc: Exception) -> Response:
        log.exception("unhandled error on %s", request.url.path[:200])
        return page(request, "500.html", {}, status=500)

    routes = [
        Route("/", index, methods=["GET", "HEAD"]),
        Route("/healthz", healthz, methods=["GET", "HEAD"]),
        Route("/flows", flows_root, methods=["GET", "HEAD"]),
        Route("/flows/{flow_id}", flow_page, methods=["GET", "HEAD"]),
        Route("/flows/{flow_id}/flow.yaml", flow_yaml, methods=["GET", "HEAD"]),
        Route("/flows/{flow_id}/cast", flow_cast, methods=["GET", "HEAD"]),
        Mount("/static", app=StaticFiles(directory=str(SITE / "static")), name="static"),
    ]
    app = Starlette(routes=routes, exception_handlers={404: not_found, 500: server_error})
    wrapped = SecurityHeaders(app)
    wrapped.catalog = catalog  # for tests and debugging
    return wrapped


def __getattr__(name: str):
    # `uvicorn flowsite.app:app` builds the app on first access, so importing this module in
    # tests doesn't load the repo's flows.
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)

