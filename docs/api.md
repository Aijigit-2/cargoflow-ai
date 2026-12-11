# API v1

Базовый путь `/api/v1/`. Полная схема — Swagger на `/api/docs/` (OpenAPI 3, генерируется из кода).

Аутентификация: `Authorization: Bearer <access>`. Для пользователя в нескольких компаниях —
заголовок `X-Organization: <slug>`.

Ошибки всегда в одном формате:
```json
{"error": {"code": "validation_error", "message": "...", "details": {"field": ["..."]}, "request_id": "..."}}
```
Списки пагинируются: `?page=2&page_size=50` (макс. 100) → `{count, next, previous, results}`.

## Auth — `/auth/`

| Метод | Путь | Кто | Описание |
|---|---|---|---|
| POST | `register/` | все | Регистрация компании: пользователь + организация + роль OWNER |
| POST | `login/` | все | Вход по email и паролю |
| POST | `refresh/` | cookie | Новый access, ротация refresh-cookie |
| POST | `logout/` | cookie | Отзыв refresh, очистка cookie |
| GET/PATCH | `me/` | вошедший | Профиль и список членств |
| POST | `password/change/` | вошедший | Смена пароля (другие сеансы завершаются) |
| POST | `password/forgot/` | все | Письмо со ссылкой сброса (всегда 202) |
| POST | `password/reset/` | все | Новый пароль по `uid` + `token` |
| GET/POST | `invitations/<token>/` | все | Информация о приглашении / принять его |

Ответ входа: `{"access": "...", "user": {...}}` + `Set-Cookie: cf_refresh=...; HttpOnly`.

## Organizations — `/organizations/`

| Метод | Путь | Роли |
|---|---|---|
| GET | `current/` | любой сотрудник |
| PATCH | `current/` | OWNER |
| GET | `members/`, `members/<id>/` | OWNER, MANAGER |
| PATCH | `members/<id>/` (`role`, `is_active`) | OWNER |
| GET/POST | `invitations/` (`?status=open`) | OWNER |
| POST | `invitations/<id>/revoke/` | OWNER |

## Customers — `/customers/`

| Метод | Путь | Роли |
|---|---|---|
| GET | `/`, `/<id>/` (`?search=`, `?is_active=`, `?city=`, `?ordering=name`) | любой сотрудник |
| POST, PATCH | `/`, `/<id>/` | OWNER, MANAGER |
| DELETE | `/<id>/` — только без грузов, иначе 400 `customer_in_use` | OWNER, MANAGER |

## Shipments — `/shipments/`

| Метод | Путь | Роли |
|---|---|---|
| GET | `/` — фильтры `status` (несколько), `customer`, `cargo_type`, `origin_city`, `destination_city`, `created_from/to`, `planned_from/to`; `search`; `ordering` | любой сотрудник |
| GET | `/<id>/` — включает `allowed_transitions` для роли текущего пользователя | любой сотрудник |
| POST, PATCH | `/`, `/<id>/` | OWNER, MANAGER |
| DELETE | `/<id>/` — только статус CREATED без операций | OWNER, MANAGER |
| POST | `/<id>/status/` `{status, comment}` | по таблице ролей статусов |
| GET | `/<id>/history/` | любой сотрудник |
| GET / POST | `/<id>/packages/` | чтение — все; добавление — OWNER, MANAGER, WAREHOUSE |
| DELETE | `/<id>/packages/<package_id>/` | OWNER, MANAGER, WAREHOUSE |

Стоимость (`price`, `currency`) не отдаётся и не принимается для роли WAREHOUSE.
Если у груза есть места (packages), вес, размеры и количество мест считаются по ним — менять их в грузе нельзя.

## System

`GET /health/` — без авторизации; 200 или 503 со статусом PostgreSQL, Redis и S3.
