import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    signing_key: str
    encryption_key: str
    secure_cookie: bool

    @classmethod
    def from_env(cls):
        return cls(
            os.environ["DATABASE_URL"],
            os.environ["SESSION_SIGNING_KEY"],
            os.environ["SESSION_ENCRYPTION_KEY"],
            os.environ.get("SESSION_SECURE", "true").lower() == "true",
        )
