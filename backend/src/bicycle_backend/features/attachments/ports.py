from uuid import UUID
from typing import Protocol, ContextManager, Callable, Any


class FileStorage(Protocol):
    def save(self, content: bytes) -> UUID: ...
    def download(self, metadata: dict) -> Any: ...


class SetupDocuments(Protocol):
    def transaction(self) -> ContextManager[Callable[..., Any]]: ...

    files: FileStorage


class ResultsDocuments(Protocol):
    def transaction(self) -> ContextManager[Callable[..., Any]]: ...

    files: FileStorage
