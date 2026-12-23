from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, SESSION_SECONDS
from bicycle_backend.shared.events import UserRegistered
from bicycle_backend.shared.http import body, response
from .ports import Accounts
from .types import Credentials, Registration

router = APIRouter()


def accounts(request: Request) -> Accounts:
    return request.app.state.accounts


@router.post("/users", status_code=201)
async def register(request: Request, store: Accounts = Depends(accounts)):
    details = await body(request, Registration)
    user = await run_in_threadpool(store.register, details)
    request.app.state.events.publish(UserRegistered(UUID(user["identifier"])))
    return response(user, 201, **{"Cache-Control": "no-store"})


@router.post("/sessions", status_code=201)
async def sign_in(request: Request, store: Accounts = Depends(accounts)):
    details = await body(request, Credentials)
    status, user = await run_in_threadpool(store.sign_in, details, request.client.host)
    if status != 201:
        raise HTTPException(status, "Invalid credentials" if status == 401 else "Sign-in attempt limit reached")
    token = await run_in_threadpool(request.app.state.tokens.issue, user["identifier"])
    result = response({"user": user}, 201, Location="/api/v1/sessions/current",
                      **{"Cache-Control": "no-store"})
    result.set_cookie("session", token, max_age=SESSION_SECONDS, httponly=True,
                      secure=request.app.state.settings.secure_cookie, samesite="lax", path="/")
    return result


@router.get("/sessions/current")
def current(actor=Depends(current_actor)):
    return response({"user": actor}, **{"Cache-Control": "no-store"})


@router.delete("/sessions/current", status_code=204)
def sign_out(request: Request):
    result = Response(status_code=204)
    result.delete_cookie("session", path="/", httponly=True, samesite="lax",
                         secure=request.app.state.settings.secure_cookie)
    return result
