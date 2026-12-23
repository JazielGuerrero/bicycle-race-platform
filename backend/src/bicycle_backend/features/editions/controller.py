from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from bicycle_backend.shared.actors import current_actor, optional_actor, require_role
from bicycle_backend.shared.documents import multipart
from bicycle_backend.shared.http import body, resource_identifier, response
from .ports import Editions, Profiles
from .types import Name, SetupPatch

router = APIRouter()


def profiles(request: Request) -> Profiles:
    return request.app.state.editions_profiles


def authorized(actor=Depends(current_actor)):
    require_role(actor, "organiser")
    return actor


@router.post("/organisers", status_code=201)
async def create_organisers(request: Request, actor=Depends(authorized), store: Profiles = Depends(profiles)):
    details = await body(request, Name)
    data = await run_in_threadpool(store.create, actor, "organisers", details.name)
    return response(data, 201, Location=f"/api/v1/organisers/{data['identifier']}",
                    **{"Cache-Control": "no-store"})


@router.get("/me/organisers")
def list_organisers(actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.list(actor, "organisers"), **{"Cache-Control": "no-store"})


def editions(request: Request) -> Editions:
    return request.app.state.editions


@router.post("/editions", status_code=201)
async def create_draft(request: Request, actor=Depends(authorized), store=Depends(editions)):
    filename, content, fields = await multipart(request, "setup_document", ("name",))
    try:
        details = Name.model_validate(fields)
    except ValidationError:
        raise HTTPException(422, "Invalid name")
    data = await run_in_threadpool(store.create, actor, details.name, filename, content)
    return response(data, 201, Location=f"/api/v1/editions/{data['identifier']}",
                    **{"Cache-Control": "no-store"})


@router.get("/editions")
def public_editions(store=Depends(editions)):
    return response(store.list(None, False))


@router.get("/me/editions")
def owned_editions(actor=Depends(authorized), store=Depends(editions)):
    return response(store.list(actor, True), **{"Cache-Control": "no-store"})


@router.get("/editions/{edition_identifier}")
def read_draft(edition_identifier: str, actor=Depends(optional_actor), store=Depends(editions)):
    data = store.read(actor, resource_identifier(edition_identifier))
    if data is None:
        raise HTTPException(404, "Edition not found")
    return response(data, **{"Cache-Control": "no-store"})


@router.patch("/editions/{edition_identifier}")
async def patch_draft(edition_identifier: str, request: Request, actor=Depends(authorized),
                      store=Depends(editions)):
    details = await body(request, SetupPatch, "application/merge-patch+json")
    data = await run_in_threadpool(store.patch, actor, resource_identifier(edition_identifier),
                                   details.model_dump(exclude_unset=True))
    return response(data, **{"Cache-Control": "no-store"})
