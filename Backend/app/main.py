import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.api.routes import router
from app.domain.entities import (
    AuthenticationError,
    BudgetExceeded,
    DomainError,
    NotFound,
    PayloadTooLarge,
    RevisionConflict,
)
from app.infrastructure.settings import settings


@asynccontextmanager
async def lifespan(app):
    from app.infrastructure.security import JWTTokenCodec
    from app.infrastructure.worker import loop

    JWTTokenCodec()

    stop = threading.Event()
    thread = None
    if settings.seed_demo:
        from app.infrastructure.seed import seed

        seed()
    if settings.run_worker:
        thread = threading.Thread(target=loop, args=(stop,), daemon=True)
        thread.start()
    yield
    stop.set()
    if thread:
        thread.join(timeout=2)


def create_app():
    app = FastAPI(title="CareerFlow API", version="1.0.0", lifespan=lifespan)
    origins = [v.strip() for v in settings.cors_origins.split(",") if v.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def secure_headers(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and origin and origin not in origins:
            return JSONResponse({"detail": "Недопустимый источник запроса"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request, exc):
        return JSONResponse(
            {"detail": exc.message},
            status_code=next(
                (
                    code
                    for cls, code in (
                        (AuthenticationError, 401),
                        (NotFound, 404),
                        (RevisionConflict, 409),
                        (BudgetExceeded, 429),
                        (PayloadTooLarge, 413),
                    )
                    if isinstance(exc, cls)
                ),
                400,
            ),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error(request, exc):
        return JSONResponse(
            {"detail": "Конфликт данных. Обновите страницу и повторите."}, status_code=409
        )

    @app.exception_handler(StaleDataError)
    async def stale_error(request, exc):
        return JSONResponse(
            {"detail": "Запись изменена другим запросом. Обновите страницу."}, status_code=409
        )

    app.include_router(router)
    return app


app = create_app()
