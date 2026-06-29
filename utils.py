from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd


TASK_TYPE_ORDER = [
    "Б/У вспомогательное оборудование",
    "Вспомогательное оборудование",
    "Б/У автоматизация",
    "Автоматизация",
    "Б/У оборудование",
    "Оборудование",
    "Прочее",
]

OPERATION_ORDER = [
    "Фотографирование",
    "Разукомплектация",
    "Комплектация",
    "Осмотр",
    "Подготовка / прочее",
]


def normalize_title(title: str) -> str:
    return str(title or "").upper().replace("Ё", "Е")


def classify_task(title: str) -> tuple[str, str]:
    normalized = normalize_title(title)

    if "Б/У ВСПОМОГАТЕЛЬНОЕ ОБОРУДОВАНИЕ" in normalized:
        task_type = "Б/У вспомогательное оборудование"
    elif "ВСПОМОГАТЕЛЬНОЕ" in normalized:
        task_type = "Вспомогательное оборудование"
    elif "Б/У АВТОМАТИЗАЦИЯ" in normalized:
        task_type = "Б/У автоматизация"
    elif "АВТОМАТИЗАЦИЯ" in normalized:
        task_type = "Автоматизация"
    elif "Б/У ОБОРУДОВАНИЕ" in normalized:
        task_type = "Б/У оборудование"
    elif "ОБОРУДОВАНИЕ" in normalized:
        task_type = "Оборудование"
    else:
        task_type = "Прочее"

    if "ФОТОГРАФИРОВАНИЕ" in normalized or "ФОТОГРАФИРОВАН" in normalized:
        operation = "Фотографирование"
    elif "РАЗУКОМПЛЕКТАЦИЯ" in normalized or "РАЗУКОМПЛЕКТ" in normalized:
        operation = "Разукомплектация"
    elif "КОМПЛЕКТАЦИЯ" in normalized and "РАЗУКОМПЛЕКТАЦИЯ" not in normalized:
        operation = "Комплектация"
    elif "ОСМОТР" in normalized:
        operation = "Осмотр"
    else:
        operation = "Подготовка / прочее"

    return task_type, operation


def build_tasks_frame(tasks: list[dict[str, Any]], users: dict[int, str]) -> pd.DataFrame:
    records = []
    for task in tasks:
        title = field(task, "TITLE", "title") or ""
        task_type, operation = classify_task(title)
        status = safe_int(field(task, "REAL_STATUS", "realStatus", "real_status")) or safe_int(field(task, "STATUS", "status"))
        raw_status = safe_int(field(task, "STATUS", "status"))
        responsible_id = safe_int(field(task, "RESPONSIBLE_ID", "responsibleId", "responsible_id"))
        created_by_id = safe_int(field(task, "CREATED_BY", "createdBy", "created_by_id"))
        deadline = parse_datetime(field(task, "DEADLINE", "deadline"))
        created_date = parse_datetime(field(task, "CREATED_DATE", "createdDate", "created_date"))
        closed_date = parse_datetime(field(task, "CLOSED_DATE", "closedDate", "closed_date"))
        is_closed = status == 5 or raw_status == 5

        records.append(
            {
                "ID": safe_int(field(task, "ID", "id")),
                "Название": title,
                "Статус": "Закрыта" if is_closed else "Открыта",
                "Срочность": urgency(deadline, is_closed),
                "Тип задачи": task_type,
                "Операция": operation,
                "Исполнитель": users.get(responsible_id, f"ID {responsible_id}" if responsible_id else ""),
                "Постановщик": users.get(created_by_id, f"ID {created_by_id}" if created_by_id else ""),
                "Участники": participants_text(responsible_id, created_by_id, users),
                "Создана": created_date,
                "Закрыта": closed_date,
                "Срок": deadline,
                "Ответственный ID": responsible_id,
                "Постановщик ID": created_by_id,
                "Группа ID": safe_int(field(task, "GROUP_ID", "groupId", "group_id")),
            }
        )

    frame = pd.DataFrame(records)
    if frame.empty:
        return empty_tasks_frame()
    return frame.sort_values("Создана", ascending=False, na_position="last")


def apply_filters(
    frame: pd.DataFrame,
    date_field: str,
    date_from,
    date_to,
    task_types: list[str],
    operations: list[str],
    participants: list[str],
    responsible: list[str],
    creators: list[str],
    status: str,
    task_id: str,
    title_query: str,
) -> pd.DataFrame:
    result = frame.copy()

    if date_from:
        result = result[result[date_field].dt.date >= date_from]
    if date_to:
        result = result[result[date_field].dt.date <= date_to]
    if task_types:
        result = result[result["Тип задачи"].isin(task_types)]
    if operations:
        result = result[result["Операция"].isin(operations)]
    if responsible:
        result = result[result["Исполнитель"].isin(responsible)]
    if creators:
        result = result[result["Постановщик"].isin(creators)]
    if participants:
        result = result[result["Участники"].apply(lambda value: any(item in value for item in participants))]
    if status != "Все":
        result = result[result["Статус"] == status]
    if task_id.strip():
        result = result[result["ID"].astype("Int64").astype(str).str.contains(task_id.strip(), na=False)]
    if title_query.strip():
        query = title_query.strip().casefold()
        result = result[result["Название"].astype(str).str.casefold().str.contains(query, na=False)]

    return result


def summary_numbers(frame: pd.DataFrame) -> dict[str, int]:
    if frame.empty:
        return {"total": 0, "open": 0, "closed": 0, "overdue": 0, "no_deadline": 0}
    return {
        "total": int(len(frame)),
        "open": int((frame["Статус"] == "Открыта").sum()),
        "closed": int((frame["Статус"] == "Закрыта").sum()),
        "overdue": int((frame["Срочность"] == "Просрочена").sum()),
        "no_deadline": int((frame["Срочность"] == "Без срока").sum()),
    }


def display_frame(frame: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "ID",
        "Название",
        "Статус",
        "Срочность",
        "Тип задачи",
        "Операция",
        "Исполнитель",
        "Постановщик",
        "Создана",
        "Закрыта",
        "Срок",
    ]
    result = frame[columns].copy()
    for column in ["Создана", "Закрыта", "Срок"]:
        result[column] = result[column].dt.strftime("%d.%m.%Y").fillna("")
    return result


def csv_bytes(frame: pd.DataFrame) -> bytes:
    return display_frame(frame).to_csv(index=False, sep=";").encode("utf-8-sig")


def field(source: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in source:
            return source[name]
    return None


def safe_int(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_datetime(value: Any) -> pd.Timestamp:
    if not value:
        return pd.NaT
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return pd.NaT
    return parsed.tz_convert(None)


def urgency(deadline: pd.Timestamp, is_closed: bool) -> str:
    if pd.isna(deadline):
        return "Без срока"
    if is_closed:
        return "Выполнена"
    now = pd.Timestamp(datetime.now(timezone.utc).replace(tzinfo=None))
    return "Просрочена" if deadline < now else "В срок"


def participants_text(responsible_id: int | None, created_by_id: int | None, users: dict[int, str]) -> str:
    names = []
    for user_id in (responsible_id, created_by_id):
        if user_id:
            names.append(users.get(user_id, f"ID {user_id}"))
    return " | ".join(dict.fromkeys(names))


def empty_tasks_frame() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "ID",
            "Название",
            "Статус",
            "Срочность",
            "Тип задачи",
            "Операция",
            "Исполнитель",
            "Постановщик",
            "Участники",
            "Создана",
            "Закрыта",
            "Срок",
            "Ответственный ID",
            "Постановщик ID",
            "Группа ID",
        ]
    )
