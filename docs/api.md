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

## System

`GET /health/` — без авторизации; 200 или 503 со статусом PostgreSQL, Redis и S3.
