from uuid import UUID
from typing import Protocol, ContextManager, Callable, Any


class FileStorage(Protocol):
    def save(self, content: bytes) -> UUID: ...
    def available(self, identifier: str) -> bool: ...


class Profiles(Protocol):
    def transaction(self) -> ContextManager[Callable[..., Any]]: ...


class Editions(Protocol):
    def transaction(self) -> ContextManager[Callable[..., Any]]: ...

    files: FileStorage
