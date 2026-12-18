"""ACW Identity development service. Use one process and an isolated volume."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import flow
import review
import sessions
from showcase import Showcase
from access import Access, origin
from hooks import Webhooks
from storage import Store
from verifier import Verifier

STATIC = Path(__file__).parent / "static"


def make_app():
    password = os.environ.get("ACW_ADMIN_PASSWORD","")
    if len(password) < 32 or len(password) > 512 or not password.isprintable() or password.strip()!=password:
        raise ValueError("Set ACW_ADMIN_PASSWORD to 32–512 characters. Use openssl rand -hex 32.")
    base_url = origin(os.environ.get("ACW_BASE_URL","http://127.0.0.1:8000"))
    provider = os.environ.get("ACW_PROVIDER","simulator")
    if provider not in ("simulator","eudi_sandbox"):
        raise ValueError("ACW_PROVIDER must be simulator or eudi_sandbox.")
    if provider == "eudi_sandbox" and not base_url.startswith("https://"):
        raise ValueError("A wallet sandbox requires a public ACW_BASE_URL with HTTPS.")
    verifier = Verifier.from_env() if provider == "eudi_sandbox" else None
    hooks = Webhooks.from_env()
    store = Store(os.environ.get("ACW_DATA_DIR","./data"), base_url, password, provider, hooks)
    access = Access(store, password)
    demos = Showcase(store, access, enabled=bool(verifier and os.environ.get("EUDI_TRUST_MODE") == "dyou"))
    with store.db() as db:
        review.install(db)
    with store.write() as db:
        store.expire(db)

    def tick():
        with store.write() as db:
            store.expire(db)
            demos.expire()
        if hooks.enabled:
            with store.db() as db:
                hooks.dispatch(db)

    async def worker():
        while True:
            try:
                await asyncio.to_thread(tick)
            except Exception:
                logging.error("Maintenance failed. Check data volume and webhook configuration.")
            await asyncio.sleep(1 if hooks.enabled else 5)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(worker())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    app = FastAPI(title="ACW Identity · Test API", version="1.0.0", lifespan=lifespan,
                  description="Synthetic tests only. Use your workspace key as a Bearer token. "
                              "Review changes require the same-origin operator console.",
                  docs_url=None, redoc_url=None)
    app.state.store = store
    app.state.verifier = verifier

    @app.middleware("http")
    async def guard(request: Request, call_next):
        def error(status, msg):
            return JSONResponse({"detail":msg}, status_code=status)
        # Exempt the container health probe. Never derive external URLs from arbitrary
        # Host or Forwarded headers, even behind a reverse proxy.
        if request.url.path != "/healthz" and request.headers.get("host","").lower()!=urlsplit(base_url).netloc:
            return error(400, "Host differs from ACW_BASE_URL.")
        if request.method not in ("GET","HEAD"):
            bearer = request.url.path.startswith("/v1/") and "authorization" in request.headers
            source = request.headers.get("origin")
            if source != base_url and not (bearer and source is None):
                return error(403, "Request origin must match ACW_BASE_URL.")
            if request.headers.get("transfer-encoding"):
                return error(413, "Use a bounded JSON request.")
            length = request.headers.get("content-length","0")
            if not length.isascii() or not length.isdigit() or len(length)>5 or int(length)>8192:
                return error(413, "The request is too large.")
            if int(length) and request.headers.get("content-type","").split(";")[0].strip().lower()!="application/json":
                return error(415, "Send JSON.")
        response = await call_next(request)
        response.headers.update({
            "Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
            "X-Frame-Options":"DENY", "Referrer-Policy":"same-origin",
            "X-Robots-Tag":"noindex, nofollow",
            "Permissions-Policy":"camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; "
              "img-src 'self' data:; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; "
              "base-uri 'none'; form-action 'self'; object-src 'none'",
        })
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail":"Invalid request. Check the required fields and their formats."},422)

    @app.get("/healthz", include_in_schema=False)
    def health():
        with store.db() as db:
            db.execute("SELECT id FROM workspaces LIMIT 1").fetchone()
        return {"ok":True, "test_only":True, "provider":provider}

    @app.get("/", include_in_schema=False)
    def console():
        return FileResponse(STATIC / "index.html")

    @app.get("/showcase", include_in_schema=False)
    def showcase():
        return FileResponse(STATIC / "showcase.html")

    @app.get("/showcase/setup", include_in_schema=False)
    def setup_guide():
        return FileResponse(STATIC / "setup.html")

    @app.get("/return", include_in_schema=False)
    @app.get("/verify", include_in_schema=False)
    def holder():
        return FileResponse(STATIC / "holder.html")

    app.include_router(access.router(demo_passwords=demos.enabled))
    app.include_router(sessions.router(store, access.auth))
    app.include_router(review.router(store, access.auth))
    app.include_router(demos.router(verifier))
    app.include_router(flow.router(store, verifier, demos))
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    schema = app.openapi()
    schema["components"]["securitySchemes"] = {"workspaceKey":{"type":"http","scheme":"bearer"},
                                               "operator":{"type":"apiKey","in":"cookie","name":access.cookie}}
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            operation["security"] = ([{"operator":[]}] if "/review" in path and method=="post"
                                     else [{"workspaceKey":[]}])
    return app


