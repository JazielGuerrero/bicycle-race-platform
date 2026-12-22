"""Framework bootstrap only; product routes are deferred."""

from fastapi import FastAPI

app = FastAPI(title="Bicycle race platform", openapi_url=None, docs_url=None, redoc_url=None)
