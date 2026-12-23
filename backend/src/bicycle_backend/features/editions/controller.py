from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool
from bicycle_backend.shared.actors import current_actor, require_role
from bicycle_backend.shared.http import body, response
from .ports import Profiles
from .types import Name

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
    return response(data, 201, **{"Cache-Control": "no-store"})


@router.get("/me/organisers")
def list_organisers(actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.list(actor, "organisers"), **{"Cache-Control": "no-store"})
