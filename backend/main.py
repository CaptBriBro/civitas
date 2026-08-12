import argparse
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from db.database import init_db
from api.router import api_router

def create_app() -> FastAPI:
    init_db()

    app = FastAPI(
        title="Civitas Client Local Backend",
        description="Local backend server supporting Civitas Client Workspace, Ollama integration, and proposal drafting.",
        version="2.1.0"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api")
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "civitas_client_backend", "mode": settings.CIVITAS_MODE}

    return app

app = create_app()

def main():
    parser = argparse.ArgumentParser(description="Civitas Client Local Backend")
    parser.add_argument("--port", type=int, default=settings.PORT)
    parser.add_argument("--host", default=settings.HOST)
    parser.add_argument("--dev", action="store_true", help="Force DEV mode targeting local civitas_backend")
    args = parser.parse_args()

    if args.dev:
        settings.CIVITAS_MODE = "dev"

    print(f"Civitas Client Backend running on http://{args.host}:{args.port} (Mode: {settings.CIVITAS_MODE})")
    uvicorn.run("main:app", host=args.host, port=args.port, reload=True)


if __name__ == "__main__":
    main()
