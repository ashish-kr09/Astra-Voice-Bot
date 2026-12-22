from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from astra.api.routes import chat, health, languages, memory, tools
from astra.api.routes import settings as settings_route
from astra.services.runtime import Runtime


def create_app(runtime: Runtime) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await runtime.close()

    app = FastAPI(title="Astra", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=runtime.settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Attach runtime to routers for simple DI without globals.
    for r in (
        chat.router,
        health.router,
        languages.router,
        memory.router,
        settings_route.router,
        tools.router,
    ):
        r.runtime = runtime  # type: ignore[attr-defined]

    app.include_router(health.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")
    app.include_router(languages.router, prefix="/api")
    app.include_router(tools.router, prefix="/api")
    app.include_router(memory.router, prefix="/api")
    app.include_router(settings_route.router, prefix="/api")

    return app
