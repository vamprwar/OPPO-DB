from __future__ import annotations

import os
from datetime import datetime

import pandas as pd
import streamlit as st

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> None:
        return None

from bitrix_client import BitrixClient
from utils import (
    OPERATION_ORDER,
    TASK_TYPE_ORDER,
    apply_filters,
    build_tasks_frame,
    csv_bytes,
    display_frame,
    field,
    summary_numbers,
)


st.set_page_config(
    page_title="Битрикс24 Анализатор",
    page_icon="📊",
    layout="wide",
)

load_dotenv()


def get_webhook_url() -> str:
    try:
        secret_value = st.secrets["BITRIX_WEBHOOK_URL"]
        if secret_value:
            return str(secret_value)
    except Exception:
        pass
    return os.getenv("BITRIX_WEBHOOK_URL", "")


def get_default_max_pages() -> int:
    try:
        secret_value = st.secrets.get("BITRIX_SYNC_MAX_PAGES")
        if secret_value:
            return int(secret_value)
    except Exception:
        pass
    return int(os.getenv("BITRIX_SYNC_MAX_PAGES", "5") or 5)


@st.cache_data(ttl=600, show_spinner=False)
def load_bitrix_data(webhook_url: str, max_pages: int | None) -> tuple[pd.DataFrame, str]:
    client = BitrixClient(webhook_url)
    tasks = client.load_tasks(max_pages=max_pages)
    user_ids = []
    for task in tasks:
        user_ids.extend(
            [
                field(task, "RESPONSIBLE_ID", "responsibleId", "responsible_id"),
                field(task, "CREATED_BY", "createdBy", "created_by_id"),
            ]
        )
    users = client.load_users(user_ids)
    frame = build_tasks_frame(tasks, users)
    loaded_at = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    return frame, loaded_at


def test_connection(webhook_url: str) -> None:
    client = BitrixClient(webhook_url)
    user = client.test_connection()
    name = " ".join(
        part
        for part in [
            str(user.get("LAST_NAME", "")).strip(),
            str(user.get("NAME", "")).strip(),
            str(user.get("SECOND_NAME", "")).strip(),
        ]
        if part
    )
    st.success(f"Подключение активно: {name or user.get('ID')}")


def metric_row(numbers: dict[str, int], prefix: str = "") -> None:
    cols = st.columns(5)
    cols[0].metric(f"{prefix}Всего", numbers["total"])
    cols[1].metric("Открытых", numbers["open"])
    cols[2].metric("Закрытых", numbers["closed"])
    cols[3].metric("Просрочено", numbers["overdue"])
    cols[4].metric("Без срока", numbers["no_deadline"])


def ordered_existing(values: pd.Series, preferred_order: list[str]) -> list[str]:
    existing = [value for value in preferred_order if value in set(values.dropna())]
    rest = sorted(value for value in values.dropna().unique().tolist() if value not in existing)
    return existing + rest


webhook_url = get_webhook_url()

st.title("Битрикс24 Анализатор")
st.caption("Предпродажная подготовка оборудования")

with st.sidebar:
    st.header("Загрузка")
    st.caption("Webhook хранится в Streamlit Secrets и не показывается в интерфейсе.")
    max_pages_ui = st.number_input(
        "Страниц Bitrix24 по 50 задач",
        min_value=1,
        max_value=1000,
        value=get_default_max_pages(),
        help="5 страниц = 250 последних задач. Увеличьте значение для более глубокой выборки.",
    )
    col_load, col_test = st.columns(2)
    load_clicked = col_load.button("Обновить", type="primary", use_container_width=True)
    test_clicked = col_test.button("Тест", use_container_width=True)

    if st.button("Сбросить кеш", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

if not webhook_url:
    st.error(
        "BITRIX_WEBHOOK_URL не задан. Добавьте его в Streamlit Secrets или локально в переменную окружения."
    )
    st.stop()

if test_clicked:
    try:
        test_connection(webhook_url)
    except Exception as error:
        st.error(f"Ошибка подключения: {error}")

if load_clicked:
    st.cache_data.clear()

try:
    with st.spinner("Загружаю задачи из Bitrix24..."):
        tasks_frame, loaded_at = load_bitrix_data(webhook_url, int(max_pages_ui))
except Exception as error:
    st.error(f"Не удалось загрузить задачи из Bitrix24: {error}")
    st.stop()

st.info(f"Последнее обновление: {loaded_at}. Загружено задач: {len(tasks_frame)}.")

if tasks_frame.empty:
    st.warning("Bitrix24 не вернул задачи для текущих параметров загрузки.")
    st.stop()

with st.container(border=True):
    st.subheader("Фильтры")
    row1 = st.columns([1, 1, 1, 1])
    date_field = row1[0].selectbox("Дата", ["Создана", "Закрыта", "Срок"], index=0)
    date_from = row1[1].date_input("Дата с", value=None, format="DD.MM.YYYY")
    date_to = row1[2].date_input("Дата по", value=None, format="DD.MM.YYYY")
    status = row1[3].selectbox("Статус", ["Все", "Открыта", "Закрыта"], index=0)

    row2 = st.columns([1, 1, 1, 1])
    task_types = row2[0].multiselect(
        "Тип задачи",
        ordered_existing(tasks_frame["Тип задачи"], TASK_TYPE_ORDER),
        placeholder="Все типы",
    )
    operations = row2[1].multiselect(
        "События / операции",
        ordered_existing(tasks_frame["Операция"], OPERATION_ORDER),
        placeholder="Все операции",
    )
    responsible = row2[2].multiselect(
        "Исполнитель",
        sorted(tasks_frame["Исполнитель"].dropna().unique().tolist()),
        placeholder="Все исполнители",
    )
    creators = row2[3].multiselect(
        "Постановщик",
        sorted(tasks_frame["Постановщик"].dropna().unique().tolist()),
        placeholder="Все постановщики",
    )

    row3 = st.columns([1, 1, 2])
    task_id = row3[0].text_input("ID задачи", placeholder="Например, 413824")
    title_query = row3[1].text_input("Название задачи", placeholder="Часть названия")
    participants = row3[2].multiselect(
        "Участники",
        sorted(
            set(tasks_frame["Исполнитель"].dropna().tolist())
            | set(tasks_frame["Постановщик"].dropna().tolist())
        ),
        placeholder="Исполнитель или постановщик",
    )

filtered_frame = apply_filters(
    tasks_frame,
    date_field=date_field,
    date_from=date_from,
    date_to=date_to,
    task_types=task_types,
    operations=operations,
    participants=participants,
    responsible=responsible,
    creators=creators,
    status=status,
    task_id=task_id,
    title_query=title_query,
)

st.subheader("Общая статистика")
metric_row(summary_numbers(tasks_frame), prefix="В базе: ")

st.subheader("Отфильтрованные задачи")
metric_row(summary_numbers(filtered_frame), prefix="В выборке: ")

detail_col1, detail_col2 = st.columns(2)
with detail_col1:
    st.markdown("**Типы задач в выборке**")
    st.dataframe(
        filtered_frame["Тип задачи"].value_counts().rename_axis("Тип").reset_index(name="Количество"),
        use_container_width=True,
        hide_index=True,
    )
with detail_col2:
    st.markdown("**События / операции в выборке**")
    st.dataframe(
        filtered_frame["Операция"].value_counts().rename_axis("Операция").reset_index(name="Количество"),
        use_container_width=True,
        hide_index=True,
    )

st.divider()
table_header, download_col = st.columns([3, 1])
table_header.subheader("Таблица задач")
download_col.download_button(
    "Скачать CSV",
    data=csv_bytes(filtered_frame),
    file_name="bitrix24_presales_tasks.csv",
    mime="text/csv",
    use_container_width=True,
)

st.dataframe(
    display_frame(filtered_frame),
    use_container_width=True,
    hide_index=True,
    height=620,
    column_config={
        "ID": st.column_config.NumberColumn("ID", width="small"),
        "Название": st.column_config.TextColumn("Название", width="large"),
        "Статус": st.column_config.TextColumn("Статус", width="small"),
        "Срочность": st.column_config.TextColumn("Срочность", width="small"),
    },
)
