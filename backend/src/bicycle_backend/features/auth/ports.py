from typing import Protocol
from .types import Credentials, Registration


class Accounts(Protocol):
    def register(self, details: Registration) -> dict: ...
    def sign_in(self, details: Credentials, address: str) -> tuple[int, dict | None]: ...
