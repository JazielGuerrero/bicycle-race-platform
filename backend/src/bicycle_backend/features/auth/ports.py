from typing import Protocol, ContextManager, Callable, Any


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password: str, password_hash: str) -> bool: ...


class Accounts(Protocol):
    def transaction(self) -> ContextManager[Callable[..., Any]]: ...

    passwords: PasswordHasher
    dummy_hash: str
