from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from bicycle_backend.shared.actors import current_actor, require_role
from bicycle_backend.shared.http import body, response
from .ports import Profiles
from .types import Name, Registration, Selection, EntryPatch, Reentry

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
    return response(data, 201, Location=f"/api/v1/teams/{data['identifier']}",
                    **{"Cache-Control": "no-store"})


@router.get("/me/teams")
def list_teams(actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.list(actor, "teams"), **{"Cache-Control": "no-store"})


@router.post("/riders", status_code=201)
async def create_riders(request: Request, actor=Depends(authorized), store: Profiles = Depends(profiles)):
    details = await body(request, Name)
    data = await run_in_threadpool(store.create, actor, "riders", details.name)
    return response(data, 201, Location=f"/api/v1/riders/{data['identifier']}",
                    **{"Cache-Control": "no-store"})


@router.get("/me/riders")
def list_riders(actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.list(actor, "riders"), **{"Cache-Control": "no-store"})


def profile_identifier(value: str) -> UUID:
    try:
        identifier = UUID(value)
    except ValueError:
        raise HTTPException(404, "Profile not found")
    if str(identifier) != value:
        raise HTTPException(404, "Profile not found")
    return identifier


@router.get("/teams/{team_identifier}")
def read_team(team_identifier: str, actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.read(actor, "teams", profile_identifier(team_identifier)),
                    **{"Cache-Control": "no-store"})


@router.patch("/teams/{team_identifier}")
async def rename_team(team_identifier: str, request: Request, actor=Depends(authorized),
                      store: Profiles = Depends(profiles)):
    details = await body(request, Name, "application/merge-patch+json")
    data = await run_in_threadpool(store.rename, actor, "teams",
                                   profile_identifier(team_identifier), details.name)
    return response(data, **{"Cache-Control": "no-store"})


@router.get("/riders/{rider_identifier}")
def read_rider(rider_identifier: str, actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.read(actor, "riders", profile_identifier(rider_identifier)),
                    **{"Cache-Control": "no-store"})


@router.patch("/riders/{rider_identifier}")
async def rename_rider(rider_identifier: str, request: Request, actor=Depends(authorized),
                       store: Profiles = Depends(profiles)):
    details = await body(request, Name, "application/merge-patch+json")
    data = await run_in_threadpool(store.rename, actor, "riders",
                                   profile_identifier(rider_identifier), details.name)
    return response(data, **{"Cache-Control": "no-store"})


@router.put("/teams/{team_identifier}/roster-memberships/{rider_identifier}")
def associate_rider(team_identifier: str, rider_identifier: str, actor=Depends(authorized),
                    store: Profiles = Depends(profiles)):
    membership = store.associate(actor, profile_identifier(team_identifier),
                                 profile_identifier(rider_identifier))
    headers = {"Cache-Control": "no-store"}
    if membership["created"]:
        headers["Location"] = f"/api/v1/teams/{team_identifier}/roster-memberships/{rider_identifier}"
    return response(membership["rider"], 201 if membership["created"] else 200, **headers)


@router.get("/teams/{team_identifier}/roster-memberships")
def read_roster(team_identifier: str, actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.roster(actor, profile_identifier(team_identifier)),
                    **{"Cache-Control": "no-store"})


@router.get("/me/entries")
def owned_entries(actor=Depends(authorized), store: Profiles = Depends(profiles)):
    return response(store.owned_entries(actor), **{"Cache-Control": "no-store"})


@router.get("/editions/{edition_identifier}/entries")
def edition_entries(edition_identifier: str, actor=Depends(current_actor),
                    store: Profiles = Depends(profiles)):
    require_role(actor, "organiser")
    return response(store.edition_entries(actor, profile_identifier(edition_identifier)),
                    **{"Cache-Control": "no-store"})


@router.post("/editions/{edition_identifier}/entries", status_code=201)
async def register_entry(edition_identifier: str, request: Request, actor=Depends(authorized),
                         store: Profiles = Depends(profiles)):
    details = await body(request, Registration)
    data = await run_in_threadpool(store.register_entry, actor, profile_identifier(edition_identifier),
                                   details.team_identifier, details.selected_rider_identifiers)
    return response(data, 201, Location=f"/api/v1/entries/{data['identifier']}",
                    **{"Cache-Control": "no-store"})


@router.get("/entries/{entry_identifier}")
def read_entry(entry_identifier: str, actor=Depends(current_actor), store: Profiles = Depends(profiles)):
    return response(store.read_entry(actor, profile_identifier(entry_identifier)),
                    **{"Cache-Control": "no-store"})


@router.put("/entries/{entry_identifier}/selection")
async def replace_selection(entry_identifier: str, request: Request, actor=Depends(authorized),
                            store: Profiles = Depends(profiles)):
    details = await body(request, Selection)
    data = await run_in_threadpool(store.replace_selection, actor, profile_identifier(entry_identifier),
                                   details.selected_rider_identifiers)
    return response(data, **{"Cache-Control": "no-store"})


@router.patch("/entries/{entry_identifier}")
async def patch_entry(entry_identifier: str, request: Request, actor=Depends(authorized),
                      store: Profiles = Depends(profiles)):
    details = (await body(request, EntryPatch, "application/merge-patch+json")).root
    riders = details.selected_rider_identifiers if isinstance(details, Reentry) else None
    data = await run_in_threadpool(store.patch_entry, actor, profile_identifier(entry_identifier),
                                   details.status, riders)
    return response(data, **{"Cache-Control": "no-store"})
