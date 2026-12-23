from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool
from bicycle_backend.shared.actors import current_actor, require_role
from bicycle_backend.shared.http import body, response
from .ports import Profiles
from .types import Name

router = APIRouter()


def profiles(request: Request) -> Profiles:
    return request.app.state.participation_profiles


def authorized(actor=Depends(current_actor)):
    require_role(actor, "team_lead")
    return actor


@router.post("/teams", status_code=201)
async def create_teams(request: Request, actor=Depends(authorized), store: Profiles = Depends(profiles)):
    details = await body(request, Name)
    data = await run_in_threadpool(store.create, actor, "teams", details.name)
    return response(data, 201, **{"Cache-Control": "no-store"})


@router.get("/me/teams")
def list_teams(actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.list(actor, "teams"), **{"Cache-Control": "no-store"})


@router.post("/riders", status_code=201)
async def create_riders(request: Request, actor=Depends(authorized), store: Profiles = Depends(profiles)):
    details = await body(request, Name)
    data = await run_in_threadpool(store.create, actor, "riders", details.name)
    return response(data, 201, **{"Cache-Control": "no-store"})


@router.get("/me/riders")
def list_riders(actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.list(actor, "riders"), **{"Cache-Control": "no-store"})
