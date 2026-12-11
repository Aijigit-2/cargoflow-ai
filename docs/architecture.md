# CargoFlow AI — архитектура (PHASE 0)

Дата: 2026-12-10. Статус: предложено, ждёт подтверждения.

## 1. Общая схема

```
 Browser (React SPA: staff panel + client portal + public tracking page)
        │ HTTPS
     Nginx ── /        → static frontend
        │   ── /api/    → Django (gunicorn)
        │
   Django + DRF (modular monolith) ──── PostgreSQL 16
        │              │
        │              └── S3 (SeaweedFS в dev; приватный бакет: документы, фото)
        │
      Redis ── Celery worker "default" (уведомления, PDF)
           └── Celery worker "ocr"     (PaddleOCR, отдельный Docker-образ)
```

**Почему OCR в отдельном воркере/образе:** PaddlePaddle + модели весят ~1–2 ГБ и
грузят CPU. Основной backend-образ остаётся лёгким, а OCR-задачи не блокируют API.
Это один код (тот же репозиторий, тот же Django), просто другой образ и очередь — не микросервис.

## 2. Ключевые решения (ADR)

| # | Решение | Причина |
|---|---|---|
| 1 | Modular monolith, Django-apps по доменам | Один разработчик, простая отладка и деплой |
| 2 | Shared DB, shared schema, `organization_id` в каждой бизнес-таблице | Проще, чем schema-per-tenant; изоляция через базовый QuerySet/ViewSet + тесты |
| 3 | JWT: access (15 мин) в памяти SPA, refresh (7 дней) в httpOnly Secure cookie, ротация + blacklist | Нет токенов в localStorage → меньше риск XSS-кражи |
| 4 | Shipment = заказ/груз; Package = место (коробка/паллета) внутри груза | Количество мест, веса и этикетки по местам |
| 5 | Статусы — явная таблица переходов в сервисе, `StatusEvent` пишется в той же транзакции | Запрет произвольных переходов, полная история |
| 6 | Один активный рейс на груз: частичный UNIQUE-индекс на `TripShipment(shipment)` где `is_active=true` | Защита на уровне БД, а не только кода |
| 7 | ReportLab для манифеста и этикеток (QR + Code128) | Нет системных зависимостей, надёжно в Docker |
| 8 | PyMuPDF для PDF → PNG (лимит страниц и DPI в конфиге) | Быстро, без poppler |
| 9 | Классификация документов: сначала правила/словари, ML (TF-IDF + LogReg) — экспериментально, когда будет ≥ ~50 реальных размеченных документов на класс | Нельзя честно обучать на выдуманных данных |
| 10 | DOCX в MVP не обрабатываем OCR-ом (только хранение) | Безопасность и объём работ |
| 11 | Клиент (CLIENT) — `Membership` с ролью CLIENT и FK на `Customer`; отдельный набор эндпоинтов `/api/v1/portal/` | Клиент физически не может попасть во внутренние API |
| 12 | Платёжного шлюза нет; подписка активируется вручную (Django admin) | Требование промпта |
| 13 | Python 3.12 в Docker (не 3.13) | Максимальная совместимость Paddle/OpenCV; Django 6.1 требует ≥3.12 |
| 14 | SeaweedFS вместо MinIO для dev S3 (PHASE 1) | Образ `minio/minio` больше недоступен в Docker Hub; SeaweedFS — Apache 2.0, S3 API. Код зависит только от S3 API, в prod можно любой S3 |
| 15 | Custom User создан в PHASE 1 | `AUTH_USER_MODEL` нельзя безопасно менять после первой миграции |
| 16 | Текущая организация: единственное членство или заголовок `X-Organization` | Один аккаунт может работать в нескольких компаниях; организация никогда не берётся из тела запроса |
| 17 | Сотрудники добавляются только по приглашению (ссылка + email) | Владелец не задаёт чужие пароли; email подтверждается фактом перехода по ссылке |
| 18 | Приём на склад — отдельная операция, которая сама проводит CREATED → RECEIVED → IN_WAREHOUSE и пишет `WarehouseEvent` (PHASE 4) | Кладовщик делает одно действие; история статусов и складской журнал остаются полными |
| 19 | Состав рейса меняется только в статусах «Запланирован» / «Погрузка»; добавление — всё или ничего, строки грузов блокируются в порядке id | Нет полу-собранных рейсов и взаимных блокировок при одновременном назначении |
| 20 | После прибытия связь «груз — рейс» деактивируется, но строка остаётся | Груз может уйти следующим плечом (транзит KZ → UZ), а манифест старого рейса не меняется |
| 21 | Сканер этикеток: USB/Bluetooth-сканер как клавиатура + камера через нативный `BarcodeDetector`, если браузер его поддерживает | Без новых npm-зависимостей; на неподдерживаемых браузерах кнопка камеры скрыта, ввод кода работает везде |
| 22 | Ошибки бизнес-правил несут `reason` (код из сервиса) | Frontend показывает точное сообщение и может реагировать на код |
| 23 | PDF с текстовым слоем читаются напрямую (PyMuPDF), OCR — только для сканов и фото (PHASE 5) | Электронные инвойсы точны на 100% и обрабатываются за доли секунды без моделей |
| 24 | Пакет `backend/ml` без Django: пайплайн, правила классификации и извлечения, метрики | Тестируется и оценивается отдельно; PaddleOCR импортируется лениво только в `ocr-worker` |
| 25 | Confidence поля = уверенность OCR строки × надёжность правила (0,9 — по подписи поля, 0,6 — по шаблону) | Честная, объяснимая оценка; это не вероятность, а подсказка, куда смотреть внимательнее |
| 26 | Качество OCR измеряется командой `evaluate_ocr` только на реальных документах с эталонным текстом | Правило 11: никаких метрик на выдуманных данных |
| 27 | В образе OCR OpenCV заменён на headless-сборку той же версии | PaddleX тянет GUI-сборку, которой нужен libGL; без неё образ меньше и стабильнее |
| 28 | Кабинет клиента и трекинг — приложение `tracking`; клиента приглашают тем же механизмом `Invitation` (role CLIENT + customer) | Один поток приглашения и входа; CHECK в БД не даёт CLIENT без клиента |
| 29 | В кабинете грузы адресуются по трек-номеру, в публичной ссылке — по отдельному токену | Трек-номер виден на этикетке, поэтому сам по себе не даёт доступа; токен можно отозвать |
| 30 | Токен хранится в открытом виде (не хеш) | Сотрудник должен иметь возможность снова скопировать ссылку; защита — энтропия 192 бита, лимит, отзыв |
| 31 | Документы скрыты от клиента по умолчанию, открываются по одному | В инвойсах коммерческие суммы; решение — за сотрудником |
| 32 | Уведомления запускаются из одного места — `change_status` (все события процесса — это смены статуса груза) | Не нужны сигналы Django; склад, рейсы и ручные изменения покрыты автоматически |
| 33 | Дедупликация через UNIQUE в БД, а не через «уже отправляли?» в коде | Работает и при гонке двух воркеров, и при повторной доставке задачи |
| 34 | Сотрудникам — только «Проблема» и «Доставлен» | Иначе центр уведомлений превращается в шум; ход работы виден на Dashboard |
| 35 | Аналитика считается запросами к БД на лету, без своих таблиц | При объёмах малой компании это быстро и всегда совпадает с данными; кеш — только если понадобится |
| 36 | Деньги в аналитике — сумма «Стоимости перевозки» по валютам, без пересчёта и без слова «выручка» | Оплат и курсов в системе нет; смешивать валюты и понятия нельзя (ТЗ, раздел 13) |
| 37 | Графики — Recharts в отдельном vendor-чанке `charts` | Грузится только на Dashboard и в аналитике |
| 38 | Без платёжного шлюза: оплата переводом, активация администратором с номером платежа | ТЗ: шлюз — только после выбора реального провайдера; ручная активация разрешена |
| 39 | Пробный период 14 дней на тарифе Business | Компания видит все функции и может оценить OCR и кабинет клиента до оплаты |
| 40 | Истёкшая подписка блокирует создание, а не чтение; 7 льготных дней после оплаченного периода | Данные компании не берутся «в заложники»; перевод может идти несколько дней |
| 41 | Лимиты и функции проверяются в сервисах, ошибка — HTTP 402 с `reason` | Один источник правды для API и UI; frontend только скрывает недоступное |
| 42 | Счёт не удаляется, только аннулируется | История оплат — финансовый след |

## 3. Модель данных (черновик, детали — в docs/database.md в PHASE 2–3)

- **Organization**(name, slug, country, currency, is_demo, public_tracking_enabled)
- **User** (custom, email-логин) ↔ **Membership**(user, organization, role, customer?, is_active)
- **Customer**(org, name, phone, email, company, notes)
- **Shipment**(org, tracking_number UNIQUE, internal_number, customer, sender/recipient name+phone,
  origin/destination country+city, weight_kg, length/width/height_cm, volume_m3, pieces, cargo_type,
  price Decimal + currency, status, planned_delivery_at, created_by)
- **Package**(org, shipment, seq, weight, dims, barcode)
- **StatusEvent**(org, shipment, from_status, to_status, user, comment, metadata JSON, created_at)
- **WarehouseLocation**(org, code, name) / **WarehouseEvent**(org, shipment, type, location, weight, dims, damaged, comment, user)
- **Trip**(org, number, origin, destination, departure/eta/arrived_at, carrier, vehicle, driver, status)
- **TripShipment**(org, trip, shipment, is_active, added_at, removed_at) + partial unique
- **TripStatusEvent**
- **Document**(org, file key, mime, size, sha256, kind, shipment?/trip?/customer?, visible_to_client, uploaded_by)
- **OCRResult**(document, status, pages JSON, text, mean_confidence, duration_ms, engine_version)
- **DocumentClassification**(document, predicted_kind, method rules/ml, confidence)
- **ExtractedField**(document, field, value, source_span, confidence, review_status, corrected_value)
- **TrackingToken**(org, shipment, token UNIQUE, is_active, expires_at)
- **Notification**(org, recipient, channel, event, payload, status, attempts, dedup_key UNIQUE)
- **AuditLog**(org, user, action, object_type, object_id, changes JSON, ip)
- **Plan**, **Subscription**(org, plan, status trial/active/past_due/cancelled, period), **BillingRecord**

## 4. Статусы груза — допустимые переходы

```
CREATED → RECEIVED | CANCELLED
RECEIVED → IN_WAREHOUSE | EXCEPTION | CANCELLED
IN_WAREHOUSE → READY_FOR_DISPATCH | EXCEPTION | CANCELLED
READY_FOR_DISPATCH → ASSIGNED_TO_TRIP | IN_WAREHOUSE | EXCEPTION
ASSIGNED_TO_TRIP → IN_TRANSIT (только через отправку рейса) | READY_FOR_DISPATCH (снятие с рейса)
IN_TRANSIT → ARRIVED_AT_DESTINATION (через прибытие рейса) | EXCEPTION
ARRIVED_AT_DESTINATION → OUT_FOR_DELIVERY | IN_WAREHOUSE (перегруз/следующий рейс) | EXCEPTION
OUT_FOR_DELIVERY → DELIVERED | EXCEPTION
EXCEPTION → (предыдущий рабочий статус) | CANCELLED
DELIVERED, CANCELLED — конечные
```
Переходы, привязанные к рейсу, разрешены только из сервиса рейсов.

## 5. Технические риски

| Риск | Влияние | Что делаем |
|---|---|---|
| Объём работ огромный для одного человека | Высокое | Жёсткий MVP-срез (roadmap.md), AI-модуль после рабочего ядра |
| PaddleOCR: качество на русских/кыргызских сканах, особенно рукописных | Высокое | В PHASE 5 — замер CER/WER на 20–30 реальных документах до обещаний; кириллическая модель PP-OCRv5 проверяется отдельно |
| PaddleOCR на CPU медленный (секунды на страницу), тяжёлый образ | Среднее | Отдельный worker, лимит страниц, mobile-модели |
| Нет реальных документов для обучения/оценки | Высокое | Начать собирать сейчас (интервью с 3–5 экспедиторами); до этого — правила |
| Утечка данных между организациями | Критическое | Базовые классы + обязательные тесты на каждый эндпоинт |
| Хранение данных контейнера Claude временное | Среднее | Нужен GitHub-репозиторий до начала PHASE 1 |
| Платежи в KG | Низкое (вне MVP) | Ручная активация |
