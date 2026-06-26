from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config_backend import settings
from backend.routers import assets, file_manager, local_file, tts, video_preprocess


def create_app() -> FastAPI:
    app = FastAPI(title="GameAssetsTools API")

    origins = [o.strip() for o in (settings.CORS_ORIGINS or "").split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(assets.router, prefix="/api")
    app.include_router(file_manager.router, prefix="/api")
    app.include_router(local_file.router, prefix="/api")
    app.include_router(tts.router, prefix="/api")
    app.include_router(video_preprocess.router, prefix="/api")

    @app.get("/health")
    def health():
        return {"ok": True}

    return app


app = create_app()

