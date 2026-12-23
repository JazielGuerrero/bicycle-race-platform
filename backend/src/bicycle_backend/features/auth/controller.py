from datetime import timedelta
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg.errors import UniqueViolation
from starlette.concurrency import run_in_threadpool

from bicycle_backend.shared.actors import current_actor, SESSION_SECONDS
from bicycle_backend.shared.events import UserRegistered
from bicycle_backend.shared.http import body, response
from .ports import Accounts
from .types import Credentials, Registration


def normalized_email(details):
    email = details.email.strip().lower()
    try:
        validate_email(email, check_deliverability=False, test_environment=True)
    except EmailNotValidError:
        raise HTTPException(422, "Invalid fields")
    if not details.password:
        raise HTTPException(422, "Invalid fields")
    return email


class AccountController:
    def __init__(self, store: Accounts):
        self.store = store

    @staticmethod
    def summary(user):
        return {key: user[key] for key in ("identifier", "name", "role")}

    def register(self, details):
        email = normalized_email(details)
        name = details.name.strip()
        if not name:
            raise HTTPException(422, "Invalid fields")
        try:
            with self.store.transaction() as query:
                user = query(
                    "insert_user",
                    name,
                    email,
                    self.store.passwords.hash(details.password),
                    details.role,
                )
                return self.summary(user)
        except UniqueViolation:
            raise HTTPException(409, "Email already registered")

    def sign_in(self, details, address):
        email = normalized_email(details)
        with self.store.transaction() as query:
            query("acquire_text_lock", email + chr(31) + address)
            now = query("decision_clock")
            query("delete_failures", email, address, now - timedelta(seconds=60))
            if query("count_failures", email, address) >= 10:
                return 429, None
            user = query("user_by_email", email)
            password_hash = user["password_hash"] if user else self.store.dummy_hash
            if (
                not self.store.passwords.verify(details.password, password_hash)
                or user is None
            ):
                query("insert_failure", email, address, query("decision_clock"))
                return 401, None
            return 201, self.summary(user)


router = APIRouter()


def accounts(request: Request) -> AccountController:
    return AccountController(request.app.state.accounts)


@router.post("/users", status_code=201)
async def register(request: Request, store: AccountController = Depends(accounts)):
    details = await body(request, Registration)
    user = await run_in_threadpool(store.register, details)
    request.app.state.events.publish(UserRegistered(UUID(user["identifier"])))
    return response(user, 201, **{"Cache-Control": "no-store"})


@router.post("/sessions", status_code=201)
async def sign_in(request: Request, store: AccountController = Depends(accounts)):
    details = await body(request, Credentials)
    status, user = await run_in_threadpool(store.sign_in, details, request.client.host)
    if status != 201:
        raise HTTPException(
            status,
            "Invalid credentials" if status == 401 else "Sign-in attempt limit reached",
        )
    token = await run_in_threadpool(request.app.state.tokens.issue, user["identifier"])
    result = response(
        {"user": user},
        201,
        Location="/api/v1/sessions/current",
        **{"Cache-Control": "no-store"}
    )
    result.set_cookie(
        "session",
        token,
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=request.app.state.settings.secure_cookie,
        samesite="lax",
        path="/",
    )
    return result


@router.get("/sessions/current")
def current(actor=Depends(current_actor)):
    return response({"user": actor}, **{"Cache-Control": "no-store"})


@router.delete("/sessions/current", status_code=204)
def sign_out(request: Request):
    result = Response(status_code=204)
    result.delete_cookie(
        "session",
        path="/",
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.secure_cookie,
    )
    return result
