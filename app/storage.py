import json
from pathlib import Path


class Storage:
    def __init__(self, path: str = "data/watcher.json") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            self.data = {"initialized": False, "seen": [], "recipients": {}}
            self._save()

    def _save(self) -> None:
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def is_seen(self, source: str, external_id: str) -> bool:
        return f"{source}:{external_id}" in self.data["seen"]

    def mark_seen(self, source: str, external_id: str) -> None:
        key = f"{source}:{external_id}"
        if key not in self.data["seen"]:
            self.data["seen"].append(key)
            self.data["seen"] = self.data["seen"][-5000:]
            self._save()

    def save_recipient(self, username: str, chat_id: int) -> None:
        self.data["recipients"][username] = chat_id
        self._save()

    def recipients(self, usernames: tuple[str, ...]) -> list[int]:
        return [int(self.data["recipients"][name]) for name in usernames if name in self.data["recipients"]]

    def initialized(self) -> bool:
        return bool(self.data["initialized"])

    def set_initialized(self) -> None:
        self.data["initialized"] = True
        self._save()

