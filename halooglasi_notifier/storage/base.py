from typing import Protocol


class SeenStore(Protocol):
    def load(self) -> set[str]: ...

    def save(self, seen: set[str]) -> None: ...
