from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

import requests


TASK_SELECT = [
    "ID",
    "TITLE",
    "STATUS",
    "REAL_STATUS",
    "DEADLINE",
    "CREATED_DATE",
    "CLOSED_DATE",
    "CHANGED_DATE",
    "RESPONSIBLE_ID",
    "CREATED_BY",
    "GROUP_ID",
    "TAGS",
]


@dataclass(frozen=True)
class BitrixClient:
    webhook_url: str
    timeout: int = 45

    def __post_init__(self) -> None:
        if not self.webhook_url:
            raise ValueError("BITRIX_WEBHOOK_URL не задан")

    @property
    def base_url(self) -> str:
        url = self.webhook_url.strip()
        for suffix in ("/profile.json", "/user.current.json"):
            if url.endswith(suffix):
                url = url[: -len(suffix)]
        return url.rstrip("/")

    def call(self, method: str, payload: dict[str, Any] | None = None) -> Any:
        response = requests.post(
            f"{self.base_url}/{method}.json",
            json=payload or {},
            timeout=self.timeout,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("error"):
            description = data.get("error_description") or "Bitrix24 request failed"
            raise RuntimeError(f"{data['error']}: {description}")
        return data.get("result")

    def test_connection(self) -> dict[str, Any]:
        return self.call("user.current", {})

    def load_tasks(self, max_pages: int | None = 5) -> list[dict[str, Any]]:
        tasks: list[dict[str, Any]] = []
        start = 0
        pages_loaded = 0

        while True:
            result = self.call(
                "tasks.task.list",
                {
                    "select": TASK_SELECT,
                    "order": {"CREATED_DATE": "desc"},
                    "start": start,
                },
            )
            page = result.get("tasks", []) if isinstance(result, dict) else result or []
            tasks.extend(page)
            pages_loaded += 1

            if len(page) < 50:
                break
            if max_pages and pages_loaded >= max_pages:
                break

            next_start = result.get("next") if isinstance(result, dict) else None
            start = int(next_start) if next_start is not None else start + 50

        return tasks

    def load_users(self, user_ids: Iterable[int | str | None]) -> dict[int, str]:
        ids = sorted({int(value) for value in user_ids if str(value or "").isdigit()})
        users: dict[int, str] = {}

        for chunk in chunks(ids, 50):
            commands = {
                f"u{user_id}": f"user.get?ID={user_id}"
                for user_id in chunk
            }
            result = self.call("batch", {"halt": 0, "cmd": commands})
            result_map = (result or {}).get("result", {})

            for value in result_map.values():
                rows = value if isinstance(value, list) else [value]
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    bitrix_id = safe_int(row.get("ID"))
                    if bitrix_id is None:
                        continue
                    users[bitrix_id] = format_user_name(row)

        return users


def chunks(values: list[int], size: int) -> Iterable[list[int]]:
    for index in range(0, len(values), size):
        yield values[index : index + size]


def safe_int(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def format_user_name(user: dict[str, Any]) -> str:
    parts = [
        user.get("LAST_NAME") or user.get("lastName"),
        user.get("NAME") or user.get("name"),
        user.get("SECOND_NAME") or user.get("secondName"),
    ]
    name = " ".join(str(part).strip() for part in parts if part).strip()
    return name or f"ID {user.get('ID') or user.get('id')}"
