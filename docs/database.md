# База данных

PostgreSQL 16. Все даты — `timestamptz` (UTC), отображение в `Asia/Bishkek`. Деньги — `numeric(12,2)` + валюта.
Единицы: размеры **см**, вес **кг**, объём **м³** = Д × Ш × В / 1 000 000, округление half-up до 0,001.

Статус: PHASE 7. Таблицы следующих фаз (склад, рейсы, документы, OCR, трекинг, уведомления, подписки) добавляются по мере работы.

## ER-диаграмма

```mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : "работает в"
    ORGANIZATION ||--o{ MEMBERSHIP : "сотрудники"
    ORGANIZATION ||--o{ INVITATION : "приглашения"
    ORGANIZATION ||--o{ COUNTER : "нумерация"
    ORGANIZATION ||--o{ CUSTOMER : "клиенты"
    ORGANIZATION ||--o{ SHIPMENT : "грузы"
    CUSTOMER ||--o{ SHIPMENT : "заказывает"
    SHIPMENT ||--o{ PACKAGE : "места"
    SHIPMENT ||--o{ STATUS_EVENT : "история"
    USER ||--o{ STATUS_EVENT : "кто изменил"
    ORGANIZATION ||--o{ WAREHOUSE_LOCATION : "ячейки"
    WAREHOUSE_LOCATION |o--o{ SHIPMENT : "текущая ячейка"
    SHIPMENT ||--o{ WAREHOUSE_EVENT : "складской журнал"
    SHIPMENT ||--o{ SHIPMENT_PHOTO : "фото"
    WAREHOUSE_EVENT |o--o{ SHIPMENT_PHOTO : "к операции"
    ORGANIZATION ||--o{ TRIP : "рейсы"
    TRIP ||--o{ TRIP_SHIPMENT : "состав"
    SHIPMENT ||--o{ TRIP_SHIPMENT : "в рейсах"
    TRIP ||--o{ TRIP_STATUS_EVENT : "история"
    ORGANIZATION ||--o{ DOCUMENT : "документы"
    SHIPMENT |o--o{ DOCUMENT : "документы груза"
    DOCUMENT ||--o{ DOCUMENT_PAGE : "страницы"
    DOCUMENT ||--o| OCR_RESULT : "текст"
    DOCUMENT ||--o{ EXTRACTED_FIELD : "найденные поля"
    CUSTOMER |o--o{ MEMBERSHIP : "доступ в кабинет (CLIENT)"
    SHIPMENT ||--o{ TRACKING_TOKEN : "публичные ссылки"
    USER ||--o{ NOTIFICATION : "получает"
    NOTIFICATION ||--o{ DELIVERY : "email"
    USER ||--o| NOTIFICATION_PREFERENCE : "настройки"

    ORGANIZATION {
        bigint id PK
        varchar slug UK
        char country
        char default_currency
        bool is_demo
        bool public_tracking_enabled
        bool is_active
    }
    USER {
        bigint id PK
        varchar email UK
        varchar full_name
        bool is_active
    }
    MEMBERSHIP {
        bigint id PK
        bigint user_id FK
        bigint organization_id FK
        varchar role
        bigint customer_id FK "только у CLIENT"
        bool is_active
    }
    TRACKING_TOKEN {
        bigint id PK
        bigint organization_id FK
        bigint shipment_id FK
        varchar token UK "token_urlsafe(24)"
        bool is_active
        timestamptz revoked_at
    }
    NOTIFICATION {
        bigint id PK
        bigint organization_id FK
        bigint recipient_id FK
        varchar event
        varchar title
        varchar body
        varchar link
        varchar dedup_key "status-event:<id>"
        timestamptz read_at
    }
    DELIVERY {
        bigint notification_id FK
        varchar channel "EMAIL"
        varchar status "PENDING/SENT/FAILED/SKIPPED"
        smallint attempts
        varchar last_error
    }
    NOTIFICATION_PREFERENCE {
        bigint user_id FK
        bool email_enabled
    }
    INVITATION {
        bigint id PK
        bigint organization_id FK
        varchar email
        varchar role
        varchar token UK
        timestamptz expires_at
        timestamptz accepted_at
        timestamptz revoked_at
    }
    COUNTER {
        bigint id PK
        bigint organization_id FK
        varchar key
        bigint value
    }
    CUSTOMER {
        bigint id PK
        bigint organization_id FK
        varchar name
        varchar company_name
        varchar phone
        varchar email
        bool is_active
    }
    SHIPMENT {
        bigint id PK
        bigint organization_id FK
        varchar tracking_number UK
        varchar internal_number
        bigint customer_id FK
        varchar status
        numeric weight_kg
        numeric volume_m3
        int pieces
        numeric price
        char currency
        date planned_delivery_date
    }
    PACKAGE {
        bigint id PK
        bigint organization_id FK
        bigint shipment_id FK
        int seq
        numeric weight_kg
        numeric volume_m3
    }
    WAREHOUSE_LOCATION {
        bigint id PK
        bigint organization_id FK
        varchar code
        varchar name
        bool is_active
    }
    WAREHOUSE_EVENT {
        bigint id PK
        bigint shipment_id FK
        varchar type "RECEIVED MEASURED MOVED DAMAGE PHOTO"
        bigint location_id FK
        numeric weight_kg
        bool is_damaged
        varchar comment
        bigint user_id FK
    }
    SHIPMENT_PHOTO {
        bigint id PK
        bigint shipment_id FK
        varchar file "ключ в приватном бакете"
        varchar content_type
        int size
    }
    TRIP {
        bigint id PK
        bigint organization_id FK
        varchar number "T-000001"
        varchar origin_city
        varchar destination_city
        timestamptz planned_departure_at
        timestamptz departed_at
        timestamptz arrived_at
        varchar vehicle_number
        varchar driver_name
        numeric max_weight_kg
        numeric max_volume_m3
        varchar status
    }
    TRIP_SHIPMENT {
        bigint id PK
        bigint trip_id FK
        bigint shipment_id FK
        bool is_active
        timestamptz removed_at
    }
    TRIP_STATUS_EVENT {
        bigint id PK
        bigint trip_id FK
        varchar from_status
        varchar to_status
        varchar comment
    }
    DOCUMENT {
        bigint id PK
        bigint organization_id FK
        varchar file "ключ в приватном бакете"
        varchar original_name
        varchar sha256
        varchar doc_type
        float doc_type_confidence
        varchar status
        bigint shipment_id FK
        bool visible_to_client
        jsonb confirmed_data "что подтвердил человек"
    }
    OCR_RESULT {
        bigint document_id FK
        varchar engine
        text text
        jsonb lines
        float mean_confidence
    }
    EXTRACTED_FIELD {
        bigint document_id FK
        varchar name
        varchar value
        float confidence
        jsonb bbox
    }
    STATUS_EVENT {
        bigint id PK
        bigint organization_id FK
        bigint shipment_id FK
        varchar from_status
        varchar to_status
        bigint user_id FK
        varchar comment
        jsonb metadata
        timestamptz created_at
    }
    PLAN {
        bigint id PK
        varchar code UK
        decimal price_month
        varchar currency
        int max_staff
        int max_shipments_month
        bool has_ocr
        bool has_analytics
        bool has_client_portal
    }
    SUBSCRIPTION {
        bigint organization_id FK,UK
        bigint plan_id FK
        varchar status "TRIAL/ACTIVE/CANCELLED"
        timestamptz trial_ends_at
        timestamptz current_period_end
        bigint requested_plan_id FK
    }
    INVOICE {
        bigint organization_id FK
        varchar number UK
        bigint plan_id FK
        timestamptz period_start
        timestamptz period_end
        decimal amount
        varchar currency
        varchar status "PAID/CANCELLED"
        varchar payment_reference
    }
```

Подписка хранит только записанное состояние; «льготный период» и «истекла» вычисляются (`billing.services.state`).
Тарифы Starter/Business/Pro (2 990 / 5 990 / 9 990 KGS) создаются миграцией `billing/0002_seed_plans` — это
гипотезы из ТЗ, меняются в админке.

## Ограничения целостности

| Таблица | Ограничение |
|---|---|
| membership | UNIQUE (user, organization); CHECK (role = CLIENT и customer задан) или (role ≠ CLIENT и customer пуст) |
| invitation | UNIQUE (organization, email) WHERE открыто; тот же CHECK для customer |
| membership, invitation → customer | `CASCADE` |
| notification | **UNIQUE (recipient, dedup_key)** — одно уведомление на событие; индекс (recipient, read_at, created_at) |
| delivery | UNIQUE (notification, channel); CHECK status = SENT → sent_at задан |
| tracking_token | UNIQUE token; **UNIQUE (shipment) WHERE is_active** — одна действующая ссылка на груз |
| counter | UNIQUE (organization, key); инкремент под `SELECT … FOR UPDATE` |
| shipment | UNIQUE tracking_number (глобально); UNIQUE (organization, internal_number); CHECK weight ≥ 0, pieces ≥ 1, price ≥ 0, размеры > 0 |
| package | UNIQUE (shipment, seq); CHECK weight ≥ 0 |
| shipment → customer | `ON DELETE PROTECT` — клиента с грузами удалить нельзя (только сделать неактивным) |
| shipment → package, status_event | `CASCADE` (удаляются вместе с грузом; удалить можно только непринятый груз) |
| warehouse_location | UNIQUE (organization, code); ячейку из истории удалить нельзя (`PROTECT`), только отключить |
| shipment_photo | CHECK size > 0 |
| trip | UNIQUE (organization, number); CHECK planned_arrival ≥ planned_departure; лимиты > 0 |
| trip_shipment | **UNIQUE (shipment) WHERE is_active** — груз не может быть в двух активных рейсах; CHECK не (is_active и removed_at) |
| trip_shipment → shipment | `PROTECT` — груз из рейса не удаляется |
| document | CHECK size > 0; индекс (organization, sha256) — подсказка о дубликате |
| document_page | UNIQUE (document, number) |
| extracted_field | UNIQUE (document, name) |
| document → shipment | `SET_NULL` |

## Индексы

`shipment (organization, status)`, `(organization, created_at)`, `(organization, destination_city)`;
`customer (organization, name)`, `(organization, phone)`; `status_event (shipment, created_at)`;
`membership (organization, role)`; `warehouse_event (shipment, created_at)`; `trip (organization, status)`.

## Номера

- **Трек-номер**: `CF` + 10 символов из алфавита без похожих знаков (нет 0/O, 1/I/L), `secrets.choice` — ~10¹⁵ вариантов, глобально уникален.
- **Внутренний номер**: `S-000001`, последовательно внутри компании, без пропусков (таблица `counter`).
- **Рейс**: `T-000001`, тот же механизм (`counter`, ключ `trip`).
- **Этикетка места**: `<трек-номер>-<№ места>`, например `CF7K2M9QX4TB-2` — в QR и Code128.

## Статусы груза

Переходы — `backend/apps/shipments/statuses.py`, правила — `docs/architecture.md` §4.
Любое изменение статуса пишет `status_event` в той же транзакции (`services.change_status`).
