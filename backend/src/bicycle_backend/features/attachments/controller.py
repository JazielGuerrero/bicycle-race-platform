from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, optional_actor, require_role
from bicycle_backend.shared.documents import multipart
from bicycle_backend.shared.http import resource_identifier, response
from .ports import SetupDocuments

router = APIRouter()


def documents(request: Request) -> SetupDocuments:
    return request.app.state.setup_documents


def authorized(actor=Depends(current_actor)):
    require_role(actor, "organiser")
    return actor


@router.get("/editions/{edition_identifier}/setup-document")
def download(edition_identifier: str, actor=Depends(optional_actor), store=Depends(documents)):
    return store.download(actor, resource_identifier(edition_identifier))


@router.put("/editions/{edition_identifier}/setup-document")
async def replace(edition_identifier: str, request: Request, actor=Depends(authorized),
                  store=Depends(documents)):
    filename, content, _ = await multipart(request, "file")
    data = await run_in_threadpool(store.replace, actor, resource_identifier(edition_identifier),
                                   filename, content)
    return response(data, **{"Cache-Control": "no-store"})
