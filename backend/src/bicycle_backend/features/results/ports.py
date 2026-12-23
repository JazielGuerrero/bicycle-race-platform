from typing import Protocol, ContextManager, Callable, Any


class Results(Protocol):
    def transaction(self) -> ContextManager[Callable[..., Any]]: ...
