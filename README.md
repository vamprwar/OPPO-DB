# Битрикс24 Анализатор: предпродажная подготовка

Streamlit-приложение для анализа задач отдела предпродажной подготовки оборудования из Битрикс24.

Приложение получает данные напрямую через REST API Битрикс24, не использует React, Vite, Node.js, Express и локальную SQLite-базу как постоянное хранилище.

## Возможности

- Загрузка задач из Битрикс24 методом `tasks.task.list`.
- Подтягивание ФИО пользователей через `user.get`.
- Классификация задач по типам:
  - `Оборудование`
  - `Б/У оборудование`
  - `Автоматизация`
  - `Б/У автоматизация`
  - `Вспомогательное оборудование`
  - `Б/У вспомогательное оборудование`
  - `Прочее`
- Отдельная классификация операций:
  - `Комплектация`
  - `Разукомплектация`
  - `Фотографирование`
  - `Осмотр`
  - `Подготовка / прочее`
- Фильтры по дате, типу задачи, операции, исполнителю, постановщику, участникам, статусу, ID и названию.
- Общая статистика и отдельная статистика по текущей выборке.
- Таблица задач и выгрузка CSV.
- Дата последнего обновления.

## Файлы проекта

- `streamlit_app.py` - главный файл Streamlit.
- `bitrix_client.py` - REST-клиент Битрикс24.
- `utils.py` - классификация, фильтры и подготовка таблиц.
- `requirements.txt` - зависимости для Streamlit Community Cloud.
- `.gitignore` - исключает локальные секреты и служебные файлы.

## Локальный запуск

1. Создайте виртуальное окружение:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Установите зависимости:

```powershell
pip install -r requirements.txt
```

3. Передайте webhook локально одним из способов.

Через переменную окружения:

```powershell
$env:BITRIX_WEBHOOK_URL="https://your-domain.bitrix24.ru/rest/USER_ID/TOKEN/"
```

Или через файл `.env`, который не нужно коммитить:

```env
BITRIX_WEBHOOK_URL=https://your-domain.bitrix24.ru/rest/USER_ID/TOKEN/
BITRIX_SYNC_MAX_PAGES=5
```

4. Запустите приложение:

```powershell
streamlit run streamlit_app.py
```

## Streamlit Secrets

В Streamlit Community Cloud webhook нужно хранить в Secrets, а не в коде.

1. Откройте приложение в Streamlit Community Cloud.
2. Перейдите в `Settings`.
3. Откройте `Secrets`.
4. Добавьте:

```toml
BITRIX_WEBHOOK_URL = "https://your-domain.bitrix24.ru/rest/USER_ID/TOKEN/"
```

Если нужно изменить глубину загрузки по умолчанию, можно добавить:

```toml
BITRIX_SYNC_MAX_PAGES = "5"
```

Webhook нельзя публиковать в GitHub. Файлы `.env` и `.streamlit/secrets.toml` добавлены в `.gitignore`.

## Публикация на share.streamlit.io

1. Создайте новый GitHub-репозиторий.
2. Загрузите в него файлы проекта:
   - `streamlit_app.py`
   - `bitrix_client.py`
   - `utils.py`
   - `requirements.txt`
   - `README.md`
   - `.gitignore`
3. Откройте [share.streamlit.io](https://share.streamlit.io/).
4. Нажмите `New app`.
5. Выберите репозиторий, ветку и главный файл:

```text
streamlit_app.py
```

6. Добавьте `BITRIX_WEBHOOK_URL` в Secrets.
7. Нажмите `Deploy`.

## Безопасность

- Реальный webhook не хранится в коде.
- Для облака используется `st.secrets["BITRIX_WEBHOOK_URL"]`.
- Для локальной разработки можно использовать `.env`, но этот файл не попадает в GitHub.
- Приложение не использует постоянное локальное хранилище SQLite.
