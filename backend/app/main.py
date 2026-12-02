import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from .config import Config, load_config
from .database import Database
from .experiment import Experiment
from .websocket import COOKIE, events, verify_origin


def create_app(config: Config | None = None, database_url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        config_path = Path(os.getenv("EXPERIMENT_CONFIG", Path(__file__).parents[2] / "config.yml"))
        settings = config if config is not None else load_config(config_path)
        url = database_url or os.getenv("DATABASE_URL") or URL.create(
            "postgresql+psycopg",
            username="group_lab",
            password=os.getenv("POSTGRES_PASSWORD", "group_lab_local"),
            host="db",
            database="group_lab",
        )
        database = Database(url)
        experiment = Experiment(settings, database)
        try:
            await database.initialize()
            app.state.experiment = experiment
            yield
        finally:
            await experiment.shutdown()
            await database.engine.dispose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/api/health")
    async def health(request: Request):
        try:
            await request.app.state.experiment.database.ping()
        except SQLAlchemyError:
            raise HTTPException(503, "Database unavailable.") from None
        return {"status": "ok"}

    @app.get("/api/participant")
    async def current_participant(request: Request, response: Response):
        experiment: Experiment = request.app.state.experiment
        participant = await experiment.identify(request.cookies.get(COOKIE))
        if participant is None:
            raise HTTPException(401, "Join the experiment to continue.", {"Cache-Control": "no-store"})
        response.headers["Cache-Control"] = "no-store"
        return {"you": participant.label}

    @app.post("/api/join")
    async def join(request: Request, response: Response):
        if not verify_origin(request):
            raise HTTPException(403, "Join from the experiment page.")
        experiment: Experiment = request.app.state.experiment
        participant = await experiment.identify(request.cookies.get(COOKIE))
        if participant is None:
            participant, token = await experiment.join()
            response.set_cookie(
                COOKIE, token, httponly=True, samesite="strict", secure=request.url.scheme == "https",
                path="/api", max_age=24 * 60 * 60,
            )
        response.headers["Cache-Control"] = "no-store"
        return {"you": participant.label}

    @app.post("/api/leave", status_code=204)
    async def leave(request: Request, response: Response):
        if not verify_origin(request):
            raise HTTPException(403, "Leave from the experiment page.")
        experiment: Experiment = request.app.state.experiment
        participant = await experiment.identify(request.cookies.get(COOKIE))
        if participant is None:
            raise HTTPException(401, "The participant session has ended.", {"Cache-Control": "no-store"})
        if not await experiment.leave_completed(participant):
            raise HTTPException(409, "Wait until the experiment is complete.")
        response.delete_cookie(
            COOKIE, path="/api", httponly=True, samesite="strict", secure=request.url.scheme == "https",
        )
        response.headers["Cache-Control"] = "no-store"

    app.add_api_websocket_route("/api/events", events)
    return app


app = create_app()
