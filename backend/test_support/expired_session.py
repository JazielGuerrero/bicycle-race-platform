"""Provision an account via HTTP, then sign and seal a genuinely expired JWT."""
import os
from datetime import datetime, timezone
from uuid import uuid4

import httpx
import jwt
from cryptography.fernet import Fernet

from bicycle_backend.shared.actors import SESSION_SECONDS


def main():
    with httpx.Client(base_url=os.environ.get("BDD_API_URL", "http://localhost:8000") + "/api/v1/") as client:
        result = client.post("users", json={
            "name": "Expired Session Fixture", "email": f"{uuid4().hex}@example.test",
            "password": "fixture account password", "role": "organiser",
        })
        result.raise_for_status()
        identifier = result.json()["data"]["identifier"]
    expired = int(datetime.now(timezone.utc).timestamp()) - 86400
    token = jwt.encode({"sub": identifier, "iat": expired - SESSION_SECONDS, "exp": expired},
                       os.environ["SESSION_SIGNING_KEY"], algorithm="HS256")
    print(Fernet(os.environ["SESSION_ENCRYPTION_KEY"].encode()).encrypt(token.encode()).decode())


if __name__ == "__main__":
    main()
