import json
from pathlib import Path


class JsonSeenStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> set[str]:
        if self.path.exists():
            return set(json.loads(self.path.read_text()))
        return set()

    def save(self, seen: set[str]) -> None:
        self.path.write_text(json.dumps(list(seen)))
