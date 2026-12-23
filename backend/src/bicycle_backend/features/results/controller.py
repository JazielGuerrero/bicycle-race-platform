from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, optional_actor, require_role
from bicycle_backend.shared.http import body, resource_identifier, response
from .ports import Results
from .types import Result

router = APIRouter()


def results(request: Request) -> Results:
    return request.app.state.results


def authorized(actor=Depends(current_actor)):
    require_role(actor, "organiser")
    return actor


@router.put("/races/{race_identifier}/results/{entry_identifier}")
async def save_result(race_identifier: str, entry_identifier: str, request: Request,
                      actor=Depends(authorized), store: Results = Depends(results)):
    payload = (await body(request, Result)).root.model_dump()
    saved = await run_in_threadpool(store.save, actor, resource_identifier(race_identifier),
                                    resource_identifier(entry_identifier), payload)
    headers = {"Cache-Control": "no-store"}
    if saved["created"]:
        headers["Location"] = f"/api/v1/races/{race_identifier}/results/{entry_identifier}"
    return response(saved["item"], 201 if saved["created"] else 200, **headers)


@router.get("/races/{race_identifier}/results/{entry_identifier}")
def read_result(race_identifier: str, entry_identifier: str, actor=Depends(optional_actor),
                store: Results = Depends(results)):
    return response(store.read(actor, resource_identifier(race_identifier),
                               resource_identifier(entry_identifier)), **{"Cache-Control": "no-store"})


@router.get("/races/{race_identifier}/results")
def read_results(race_identifier: str, actor=Depends(optional_actor),
                 store: Results = Depends(results)):
    return response(store.collection(actor, resource_identifier(race_identifier)),
                    **{"Cache-Control": "no-store"})
