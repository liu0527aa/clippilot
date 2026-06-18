from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import chat, events, exports, jobs, naming, review, uploads
from app.core.config import get_settings
from app.core.errors import JobNotFoundError, MediaToolError, UploadNotFoundError
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()

    app = FastAPI(title=settings.app_name, version='0.1.0', description='Video smart editing agent')
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_origin_regex=r'https?://(localhost|127\.0\.0\.1)(:\d+)?',
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    @app.exception_handler(JobNotFoundError)
    async def handle_job_not_found(_: Request, exc: JobNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={'detail': str(exc)})

    @app.exception_handler(UploadNotFoundError)
    async def handle_upload_not_found(_: Request, exc: UploadNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={'detail': str(exc)})

    @app.exception_handler(MediaToolError)
    async def handle_media_error(_: Request, exc: MediaToolError) -> JSONResponse:
        return JSONResponse(status_code=400, content={'detail': str(exc)})

    @app.get('/health')
    async def health() -> dict[str, str]:
        return {'status': 'ok', 'service': settings.app_name}

    app.include_router(jobs.router, prefix=settings.api_prefix)
    app.include_router(events.router, prefix=settings.api_prefix)
    app.include_router(uploads.router, prefix=settings.api_prefix)
    app.include_router(exports.router, prefix=settings.api_prefix)
    app.include_router(review.router, prefix=settings.api_prefix)
    app.include_router(naming.router, prefix=settings.api_prefix)
    app.include_router(chat.router, prefix=settings.api_prefix)
    return app


app = create_app()
