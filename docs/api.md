# API v1

Базовый путь `/api/v1/`. Полная схема — Swagger на `/api/docs/` (OpenAPI 3, генерируется из кода).

Аутентификация: `Authorization: Bearer <access>`. Для пользователя в нескольких компаниях —
заголовок `X-Organization: <slug>`.

Ошибки всегда в одном формате:
```json
{"error": {"code": "validation_error", "message": "...", "details": {"field": ["..."]}, "request_id": "..."}}
```
Нарушение бизнес-правила (например, «рейс уже отправлен») приходит как `validation_error` с дополнительным полем
`"reason": "trip_locked"` — клиент может реагировать на код, не разбирая текст.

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
| GET | `/<id>/labels/` — PDF-этикетки 100×150 мм (по одной на место) с QR и Code128 | любой сотрудник |

Стоимость (`price`, `currency`) не отдаётся и не принимается для роли WAREHOUSE.
Если у груза есть места (packages), вес, размеры и количество мест считаются по ним — менять их в грузе нельзя.

В карточке груза также: `location_code`, `received_at`, `damage_reported`, `current_trip` (активный рейс или null).

## Warehouse — `/warehouse/`

| Метод | Путь | Роли |
|---|---|---|
| GET | `/locations/` (`is_active`, `search`) | любой сотрудник |
| POST, PATCH, DELETE | `/locations/`, `/locations/<id>/` — код уникален в компании; ячейку с историей нельзя удалить, только отключить | OWNER, MANAGER |
| GET | `/shipments/` — реестр: грузы в статусах Принят / На складе / Готов к отправке; фильтры `location`, `status`, `damaged`, `destination_city` | любой сотрудник |
| GET | `/shipments/lookup/?code=` — трек-номер, № груза или код этикетки `CF…-2` (регистр не важен) | любой сотрудник |
| POST | `/shipments/<id>/receive/` `{location?, weight_kg?, length_cm?, width_cm?, height_cm?, is_damaged, comment}` — CREATED → RECEIVED → IN_WAREHOUSE, либо прибывший с рейса → IN_WAREHOUSE | OWNER, MANAGER, WAREHOUSE |
| POST | `/shipments/<id>/move/` `{location}` | OWNER, MANAGER, WAREHOUSE |
| POST | `/shipments/<id>/measure/` — только до отправки и если у груза нет мест | OWNER, MANAGER, WAREHOUSE |
| POST | `/shipments/<id>/damage/` `{comment}` | OWNER, MANAGER, WAREHOUSE |
| GET | `/shipments/<id>/events/` — журнал складских операций | любой сотрудник |
| GET / POST | `/shipments/<id>/photos/` — multipart `file`, `caption`; JPG/PNG/WEBP до `MAX_PHOTO_SIZE_MB`; в ответе `url` — подписанная ссылка на `S3_SIGNED_URL_TTL` секунд | чтение — все; загрузка — OWNER, MANAGER, WAREHOUSE |

## Trips — `/trips/`

| Метод | Путь | Роли |
|---|---|---|
| GET | `/` — фильтры `status` (несколько), `destination_country`, `destination_city`, `departure_from/to`; `search`; итоги `shipments_count`, `total_weight_kg`, `total_volume_m3`, `total_pieces` | любой сотрудник |
| POST, PATCH | `/`, `/<id>/` — номер `T-000001` присваивается сервером; `max_weight_kg`, `max_volume_m3` — лимиты загрузки | OWNER, MANAGER, DISPATCHER |
| DELETE | `/<id>/` — только запланированный рейс, в котором никогда не было грузов | OWNER, MANAGER, DISPATCHER |
| GET / POST | `/<id>/shipments/` `{shipment_ids: [..]}` — только «Готов к отправке», всё или ничего, проверка лимитов | чтение — все; добавление — OWNER, MANAGER, DISPATCHER |
| DELETE | `/<id>/shipments/<shipment_id>/` — до отправки; груз → «Готов к отправке» | OWNER, MANAGER, DISPATCHER |
| POST | `/<id>/action/` `{action, comment}`: `LOADING`, `PLANNED`, `DEPART`, `DELAYED` (с причиной), `IN_TRANSIT`, `ARRIVE`, `COMPLETED`, `CANCEL` (с причиной). Доступные — в `allowed_actions` | OWNER, MANAGER, DISPATCHER |
| GET | `/<id>/history/` | любой сотрудник |
| GET | `/<id>/manifest/` — PDF «Внутренний транспортный манифест» (не официальный документ, без цен) | любой сотрудник |

## Documents — `/documents/`

Роли: OWNER, MANAGER, DISPATCHER (WAREHOUSE — нет: в инвойсах коммерческие суммы). Подтверждение, отклонение, удаление — OWNER, MANAGER.

| Метод | Путь | Что делает |
|---|---|---|
| GET | `/` — фильтры `status`, `doc_type` (несколько), `shipment`; `search` | список |
| POST | `/` multipart `file`, `shipment?` — PDF/JPG/PNG/WEBP до `MAX_DOCUMENT_SIZE_MB`, PDF до `MAX_DOCUMENT_PAGES` стр., без пароля. Тип проверяется по содержимому | загрузка → статус `QUEUED`, задача `ml.process_document` в очередь `ocr` после коммита |
| GET | `/<id>/` — `pages[].preview_url` (подписанная ссылка), `extracted_fields[]` (`value`, `confidence`, `page`, `bbox` в долях страницы, `evidence`), `ocr`, `duplicate_of` | карточка для проверки |
| GET | `/<id>/file/` → `{url, expires_in}` | подписанная ссылка на оригинал (`S3_SIGNED_URL_TTL`) |
| POST | `/<id>/reprocess/` | повторно распознать (`FAILED`, `NEEDS_REVIEW`, зависший `PROCESSING` > 15 мин) |
| POST | `/<id>/confirm/` `{doc_type, action: "create", shipment: {…как POST /shipments/}}` или `{doc_type, action: "attach", shipment_id}` | только из `NEEDS_REVIEW`; создаёт груз из **проверенных человеком** значений или привязывает к существующему |
| POST | `/<id>/reject/` `{comment}` | отклонить с причиной |
| DELETE | `/<id>/` | кроме `CONFIRMED` и `PROCESSING` |
| POST | `/<id>/visibility/` `{visible_to_client}` (OWNER, MANAGER) | открыть/закрыть оригинал клиенту груза в кабинете; только для документа, привязанного к грузу |

Статусы: `QUEUED → PROCESSING → NEEDS_REVIEW → CONFIRMED | REJECTED`, ошибка → `FAILED`.
Распознавание само по себе никогда не создаёт и не меняет груз.

## Tracking links (сотрудники)

| Метод | Путь | Роли | Что делает |
|---|---|---|---|
| GET | `/shipments/<id>/tracking-link/` → `{enabled, url, created_at}` | все сотрудники | текущая публичная ссылка груза (или `url: null`) |
| POST | `/shipments/<id>/tracking-link/` | OWNER, MANAGER, DISPATCHER | создать (или вернуть существующую) ссылку; `public_tracking_disabled`, если владелец выключил трекинг |
| DELETE | `/shipments/<id>/tracking-link/` | OWNER, MANAGER, DISPATCHER | отозвать: старая ссылка сразу перестаёт работать |

Включение/выключение для всей компании — `PATCH /organizations/current/ {public_tracking_enabled}` (только OWNER).

## Client portal access (сотрудники) — `/customers/<id>/portal-access/`

Роли: OWNER, MANAGER.

| Метод | Путь | Что делает |
|---|---|---|
| GET | `/` → `{members[], invitations[]}` | кто из клиента может входить в кабинет, открытые приглашения (с `invite_url`) |
| POST | `/` `{email}` | пригласить контакт клиента (письмо + ссылка). Сотрудника этой компании пригласить клиентом нельзя (`already_member`); неактивному клиенту — `customer_inactive` |
| DELETE | `members/<membership_id>/` | закрыть доступ |
| DELETE | `invitations/<invitation_id>/` | отменить приглашение |

Приглашение принимается тем же `POST /auth/invitations/<token>/`, что и для сотрудников.

## Client portal — `/portal/`

Только пользователь с ролью CLIENT (у сотрудника — 403 `no_client_access`). Видны **только грузы клиента,
к которому привязан доступ**; чужой трек-номер → 404.

| Метод | Путь | Что делает |
|---|---|---|
| GET | `/me/` | компания, имя клиента, включён ли публичный трекинг |
| GET | `/shipments/` — `search` (трек-номер, описание, город, получатель), `status`, `ordering` | список |
| GET | `/shipments/<tracking_number>/` | груз: маршрут, получатель, вес/объём, стоимость, история статусов (без комментариев и имён сотрудников), открытые документы |
| GET, POST | `/shipments/<tracking_number>/tracking-link/` | получить / создать ссылку, чтобы поделиться статусом |
| GET | `/shipments/<tracking_number>/documents/<id>/file/` | подписанная ссылка на документ, который компания открыла клиенту |

## Public tracking — `/tracking/<token>/`

Без авторизации, лимит `tracking` 30 запросов/мин с IP (429). Неизвестный, отозванный токен и выключенный
трекинг дают одинаковый 404. Ответ: трек-номер, компания, статус, маршрут (города/страны), мест, плановая дата,
история статусов (статус + время). Никаких имён, телефонов, цен, весов, примечаний и документов.
Заголовки `Cache-Control: no-store`, `X-Robots-Tag: noindex`, `Referrer-Policy: no-referrer`.

## Notifications — `/notifications/`

Любой вошедший пользователь (сотрудник или клиент) видит **только адресованные ему** уведомления.

| Метод | Путь | Что делает |
|---|---|---|
| GET | `/` — фильтры `read_at__isnull`, `event` | список с `deliveries[]` (канал, статус доставки, попытки) |
| GET | `/unread-count/` | `{unread}` для колокольчика |
| POST | `/<id>/read/`, `/read-all/` | отметить прочитанным → `{unread}` |
| GET, PATCH | `/preferences/` `{email_enabled}` | дублировать ли на email |

События (по смене статуса груза, после коммита транзакции): принят, на складе, добавлен в рейс, рейс отправлен,
рейс прибыл, на доставке, доставлен, проблема. Клиенту — по всем своим грузам; сотрудникам — только «Проблема»
(OWNER, MANAGER, DISPATCHER, с причиной) и «Доставлен» (OWNER, MANAGER); автор изменения себе не пишет.

## Analytics — `/analytics/`

Параметры периода: `period=today|week|month|custom` (по умолчанию month = 30 дней), для custom — `date_from`, `date_to`
(ГГГГ-ММ-ДД, не больше 366 дней). Дни считаются по Asia/Bishkek.

| Метод | Путь | Роли | Что делает |
|---|---|---|---|
| GET | `/dashboard/` | все сотрудники | KPI (создано/доставлено за период; сейчас на складе, ждут отправки, в пути, проблемы, просрочено; активные рейсы), ряд по дням, последние действия, «требуют внимания». Без денег |
| GET | `/report/` | OWNER, MANAGER | среднее время доставки и хранения (часы), задержки, проблемы, направления, по месяцам, **стоимость перевозки по валютам** (не выручка) |
| GET | `/shipments.csv` | OWNER, MANAGER | грузы, созданные за период (UTF-8 BOM, `;` — открывается в Excel) |

## Billing — `/billing/`

Оплата вручную (банковский перевод): платёжного шлюза нет. Владелец отправляет запрос, администратор платформы
после поступления денег записывает оплату (админка «Подписки → Записать оплату» или
`manage.py activate_subscription <slug> <plan> --months N --ref "<номер платежа>"`).

| Метод | Путь | Роли | Что делает |
|---|---|---|---|
| GET | `/subscription/` | все сотрудники | тариф, фактический статус (TRIAL/ACTIVE/GRACE/EXPIRED/CANCELLED), дата окончания, дней осталось, запрошенный тариф, использование (грузы за месяц, места сотрудников) |
| GET | `/plans/` | все сотрудники | публичные тарифы с ценой, лимитами и функциями |
| POST | `/request-change/` | OWNER | `{"plan": "pro"}` — запрос на переход/продление; письмо на `BILLING_ADMIN_EMAIL`. Тариф не меняется до оплаты |
| GET | `/invoices/` | OWNER | история оплат (номер, тариф, период, сумма, валюта, номер платежа, статус) |

Ограничения тарифа возвращают **HTTP 402** с `error.reason`:
`subscription_inactive` (пробный/оплаченный период и 7 льготных дней закончились — создавать нельзя, смотреть можно),
`plan_limit` (грузы в месяц или сотрудники с открытыми приглашениями), `feature_unavailable` (OCR, аналитика/CSV,
кабинет клиента — нет в тарифе Starter).

## Audit — `/audit/`

| Метод | Путь | Роли | Что делает |
|---|---|---|---|
| GET | `/` | OWNER | журнал действий компании, новые сверху; фильтры `action`, `date_from`, `date_to` (ГГГГ-ММ-ДД). Только чтение |

## System

`GET /health/` — без авторизации; 200 или 503 со статусом PostgreSQL, Redis и S3.
