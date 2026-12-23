from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from psycopg import Error, OperationalError, errors
from psycopg_pool import ConnectionPool, PoolTimeout
from starlette.exceptions import HTTPException

from .features.auth.controller import router as auth_router
from .features.auth.infrastructure.accounts import PostgresAccounts
from .features.editions.controller import router as editions_router
from .features.editions.infrastructure.profiles import PostgresProfiles as EditionProfiles
from .features.participation.controller import router as participation_router
from .features.participation.infrastructure.profiles import PostgresProfiles as ParticipationProfiles
from .features.attachments.controller import router as attachments_router
from .features.attachments.infrastructure.documents import PostgresResultsDocuments, PostgresSetupDocuments
from .features.editions.infrastructure.drafts import PostgresEditions
from .features.results.controller import router as results_router
from .features.results.infrastructure.results import PostgresResults
from .shared.documents import PrivateFiles
from .shared.actors import SessionTokens
from .shared.config import Settings
from .shared.database.gateway import Gateway
from .shared.events import InProcessDispatcher


@asynccontextmanager
async def lifespan(app):
    settings = Settings.from_env()
    with ConnectionPool(settings.database_url, open=False, min_size=1, max_size=8) as pool:
        pool.wait()
        gateway = Gateway(pool)
        app.state.settings = settings
        app.state.tokens = SessionTokens(settings, gateway)
        app.state.accounts = PostgresAccounts(gateway)
        app.state.editions_profiles = EditionProfiles(gateway)
        app.state.participation_profiles = ParticipationProfiles(gateway)
        files = PrivateFiles(os.environ.get("ATTACHMENT_DIRECTORY", "private-attachments"))
        files.clean_unreferenced(gateway.call("active_attachment_identifiers"))
        app.state.editions = PostgresEditions(gateway, files)
        app.state.setup_documents = PostgresSetupDocuments(gateway, files)
        app.state.results_documents = PostgresResultsDocuments(gateway, files)
        app.state.results = PostgresResults(gateway)
        app.state.events = InProcessDispatcher()
        yield


app = FastAPI(title="Bicycle race platform", openapi_url=None, docs_url=None,
              redoc_url=None, lifespan=lifespan)


def error(status, message):
    return JSONResponse({"error": message, "status": status}, status_code=status,
                        headers={"Cache-Control": "no-store"})


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return error(exc.status_code, str(exc.detail))


@app.exception_handler(Error)
@app.exception_handler(PoolTimeout)
async def database_error(request, exc):
    if isinstance(exc, errors.RaiseException):
        return error(409, str(exc.diag.message_primary))
    if isinstance(exc, errors.InvalidParameterValue):
        return error(422, str(exc.diag.message_primary))
    if isinstance(exc, errors.UniqueViolation):
        return error(409, "Email already registered")
    if isinstance(exc, errors.NoDataFound):
        return error(404, "Profile not found")
    if isinstance(exc, errors.InsufficientPrivilege):
        return error(403, "Forbidden")
    if isinstance(exc, (PoolTimeout, OperationalError)):
        return error(503, "Database unavailable")
    logging.error("Database failure", exc_info=exc)
    return error(500, "Unexpected database failure")


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    logging.error("Unexpected API failure", exc_info=exc)
    return error(500, "Unexpected server failure")


for router in (auth_router, editions_router, participation_router, attachments_router, results_router):
    app.include_router(router, prefix="/api/v1")
