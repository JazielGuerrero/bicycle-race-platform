from typing import Protocol, ContextManager, Callable, Any


class Profiles(Protocol):
    def transaction(self) -> ContextManager[Callable[..., Any]]: ...
