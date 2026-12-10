# База данных

PostgreSQL 16. Все даты — `timestamptz` (UTC), отображение в `Asia/Bishkek`. Деньги — `numeric(12,2)` + валюта.
Единицы: размеры **см**, вес **кг**, объём **м³** = Д × Ш × В / 1 000 000, округление half-up до 0,001.

Статус: PHASE 3. Таблицы следующих фаз (склад, рейсы, документы, OCR, трекинг, уведомления, подписки) добавляются по мере работы.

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
        bool is_active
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
```

## Ограничения целостности

| Таблица | Ограничение |
|---|---|
| membership | UNIQUE (user, organization) |
| invitation | UNIQUE (organization, email) WHERE открыто; CHECK role ≠ CLIENT |
| counter | UNIQUE (organization, key); инкремент под `SELECT … FOR UPDATE` |
| shipment | UNIQUE tracking_number (глобально); UNIQUE (organization, internal_number); CHECK weight ≥ 0, pieces ≥ 1, price ≥ 0, размеры > 0 |
| package | UNIQUE (shipment, seq); CHECK weight ≥ 0 |
| shipment → customer | `ON DELETE PROTECT` — клиента с грузами удалить нельзя (только сделать неактивным) |
| shipment → package, status_event | `CASCADE` (удаляются вместе с грузом; удалить можно только непринятый груз) |

## Индексы

`shipment (organization, status)`, `(organization, created_at)`, `(organization, destination_city)`;
`customer (organization, name)`, `(organization, phone)`; `status_event (shipment, created_at)`;
`membership (organization, role)`.

## Номера

- **Трек-номер**: `CF` + 10 символов из алфавита без похожих знаков (нет 0/O, 1/I/L), `secrets.choice` — ~10¹⁵ вариантов, глобально уникален.
- **Внутренний номер**: `S-000001`, последовательно внутри компании, без пропусков (таблица `counter`).

## Статусы груза

Переходы — `backend/apps/shipments/statuses.py`, правила — `docs/architecture.md` §4.
Любое изменение статуса пишет `status_event` в той же транзакции (`services.change_status`).
