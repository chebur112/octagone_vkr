# Telegram-бот для руководителя по данным 1С:УНФ

Бот отвечает на вопросы о продажах, закупках, ФОТ и долге по зарплате. YandexGPT выбирает отчёт и извлекает параметры из вопроса. Бот вызывает отчёт через MCP, а расширение УНФ формирует и выполняет запрос к регистрам. Если модель не выбирает готовый отчёт, бот пробует построить запрос для `/query`.

| Вопрос для проверки | Ответ на демо-базе |
| --- | ---: |
| Сколько всего продали в январе 2021? | 625 312,64 руб. |
| На какую сумму закупили в апреле 2021? | 1 116 331,12 руб. |
| Какой ФОТ за март 2021? | 600 319,98 руб. |
| Сколько мы должны сотрудникам по зарплате на начало 2022? | 838 160,20 руб. |

[Архитектура](docs/architecture.md) · [HTTP-сервис 1С](docs/1c-http-service.md) · [Эталонные вопросы](docs/test-questions.md)

## Состав

- `app/` — Telegram-бот на aiogram, клиент YandexGPT, MCP-сервер с инструментами отчётов и клиент HTTP-сервиса 1С. Пользователи, каталог метаданных и история обращений хранятся в PostgreSQL.
- `1c/` — исходники HTTP-сервиса и серверных модулей расширения УНФ. В сервисе доступны `/sales`, `/purchases`, `/payroll`, `/payroll_debt`, `/metadata`, `/lookup` и `/query`.
- `docker-compose.yml` — сервисы приложения и PostgreSQL 16.

## Запуск

Для запуска нужны Docker с Docker Compose, токен Telegram-бота, доступ к Yandex AI Studio и опубликованная база 1С:УНФ. Порядок подключения модулей расширения описан в разделе [установки HTTP-сервиса](docs/1c-http-service.md#установка-в-конфигураторе). Адрес 1С должен быть доступен из контейнера приложения.

Создайте `.env` из примера и заполните его по таблице ниже.

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

При первом запуске приложение создаёт таблицы PostgreSQL и заполняет каталог `metadata_objects`, если тот пуст. После запуска бота в журнале появляется `Start polling`. Для обновления каталога после изменения конфигурации 1С используется команда:

```bash
docker compose exec app python -m app.db.catalog
```

## Доступ к боту

Обработчик проверяет Telegram ID в таблице `users`. Для выдачи доступа откройте `psql` в контейнере PostgreSQL:

```bash
docker compose exec db sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Замените `123456789` на Telegram ID пользователя. Запрос создаст запись или разрешит доступ для существующей.

```sql
INSERT INTO users (telegram_id, name, is_allowed)
VALUES (123456789, '', true)
ON CONFLICT (telegram_id) DO UPDATE SET is_allowed = EXCLUDED.is_allowed;
```

После этого пользователь может отправить `/start` и задать один из контрольных вопросов. Итог обработки появится в `request_logs`.

## Настройка `.env`

| Переменная | Описание | Пример |
| --- | --- | --- |
| `BOT_TOKEN` | Токен бота от BotFather | `<токен>` |
| `ADMIN_IDS` | Поле конфигурации для списка Telegram ID через запятую. Доступ к боту проверяется по таблице `users`. | пустая строка |
| `YC_FOLDER_ID` | Идентификатор каталога Yandex Cloud | `b1g...` |
| `YC_API_KEY` | API-ключ сервисного аккаунта с ролью `ai.languageModels.user` | `<ключ>` |
| `UNF_BASE_URL` | Базовый адрес HTTP-сервиса УНФ | `http://host.docker.internal/unf/hs/bot` |
| `UNF_USER` | Пользователь 1С с правами вызова HTTP-методов | `bot` |
| `UNF_PASSWORD` | Пароль пользователя 1С | пустая строка для учебной базы |
| `POSTGRES_DB` | Имя базы PostgreSQL | `vkr` |
| `POSTGRES_USER` | Пользователь PostgreSQL | `vkr` |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | `<пароль>` |
| `POSTGRES_HOST` | Имя сервиса PostgreSQL в Compose | `db` |
| `POSTGRES_PORT` | Порт PostgreSQL | `5432` |
