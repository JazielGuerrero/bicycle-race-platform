from uuid import UUID

import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request

SESSION_SECONDS = 30 * 24 * 60 * 60


class SessionTokens:
    def __init__(self, settings, gateway):
        self.signing_key = settings.signing_key
        self.sealer = Fernet(settings.encryption_key.encode())
        self.gateway = gateway

    def issue(self, identifier):
        now = int(self.gateway.call("decision_clock").timestamp())
        token = jwt.encode({"sub": identifier, "iat": now, "exp": now + SESSION_SECONDS},
                           self.signing_key, algorithm="HS256")
        return self.sealer.encrypt(token.encode()).decode()

    def resolve(self, cookie):
        try:
            if not cookie:
                raise ValueError("Missing cookie")
            claims = jwt.decode(self.sealer.decrypt(cookie.encode()), self.signing_key,
                                algorithms=["HS256"], options={"verify_exp": False, "verify_iat": False,
                                "require": ["sub", "iat", "exp"]})
            now = self.gateway.call("decision_clock").timestamp()
            if type(claims["iat"]) is not int or type(claims["exp"]) is not int:
                raise ValueError("Invalid timestamps")
            if not claims["iat"] <= now < claims["exp"] or claims["exp"] - claims["iat"] != SESSION_SECONDS:
                raise ValueError("Invalid session lifetime")
            identifier = UUID(claims["sub"])
        except (InvalidToken, jwt.InvalidTokenError, ValueError, TypeError):
            raise HTTPException(401, "Invalid or expired session")
        actor = self.gateway.call("resolve_user", identifier)
        if actor is None:
            raise HTTPException(401, "Invalid or expired session")
        return actor


def current_actor(request: Request):
    return request.app.state.tokens.resolve(request.cookies.get("session"))


def require_role(actor, role):
    if actor["role"] != role:
        raise HTTPException(403, "Forbidden")


def optional_actor(request: Request):
    try:
        return current_actor(request)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        return None
