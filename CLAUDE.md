# CLAUDE.md — CargoFlow AI

B2B SaaS для небольших транспортно-экспедиторских компаний (KG → KZ → UZ).
Процесс: Заявка → Приём → Склад → Консолидация → Рейс → Транзит → Доставка → Закрытие.
AI = обработка документов (OCR + извлечение полей) с обязательной проверкой человеком.

Источник требований — мастер-промпт пользователя (`docs/master-prompt.md`, добавить при подключении репо).
Архитектура и решения: `docs/architecture.md`. План фаз: `docs/roadmap.md`.

## Текущий статус
- PHASE 0 (аудит) — завершена 2026-12-10.
- PHASE 1 (Foundation) — завершена 2026-12-10: каркас backend/frontend, docker-compose, health, CI.
- PHASE 2 (Auth + multi-tenancy) — завершена 2026-12-10: JWT (refresh в httpOnly cookie), Organization/Membership/Invitation, RBAC.
- PHASE 3 (Core operations) — завершена 2026-12-10: клиенты, грузы, места, статусы с историей, поиск/фильтры.
- PHASE 4 (Warehouse + Trips) — завершена 2026-12-10: ячейки, приём/перемещение/замер/повреждение/фото,
  рейсы (состав, отправка, прибытие), PDF-манифест и этикетки (ReportLab + DejaVu), сканер кодов.
- PHASE 5 (Documents + OCR) — завершена 2026-12-10: загрузка, `ocr-worker` (PaddleOCR, очередь `ocr`),
  текстовый слой PDF без OCR, правила классификации/извлечения (`backend/ml`), экран проверки, confirm → груз.
  Настоящий PaddleOCR в облачном контейнере Claude не проверен: закрыты deb.debian.org и хосты моделей
  (создано окружение `cargoflow-ai` с этими хостами — для следующих сессий).
- PHASE 6 (Client portal) — завершена 2026-12-10: приглашение клиента из карточки (Membership CLIENT + customer),
  `/api/v1/portal/` (свои грузы, история, открытые документы), публичная ссылка по токену `/t/<token>`
  (лимит 30/мин, отзыв, выключение владельцем), «Видно клиенту» у документов.
- PHASE 7 (Notifications + Analytics) — завершена 2026-12-10: уведомления в приложении + email (Celery, dedup,
  retry, статусы доставки), Dashboard и аналитика из БД с периодами, экспорт CSV, Recharts.
- PHASE 8 (Subscriptions) — завершена 2026-12-10: Plan/Subscription/Invoice, пробный период 14 дней (Business),
  льготные 7 дней, лимиты и функции тарифа (HTTP 402 + reason), ручная активация (админка / `activate_subscription`),
  экран «Подписка» для владельца, баннер, скрытие недоступных разделов.
- PHASE 9 (Quality + Production) — завершена 2026-12-10: журнал действий (`apps/audit`), `seed_demo`,
  тесты N+1, `docker-compose.prod.yml` + Nginx (TLS, `FILES_DOMAIN`), бэкап/восстановление, `docs/deployment.md`,
  `docs/demo-scenario.md`. Prod-стек проверен локально; на реальный VPS не выкладывался.

## Стек (зафиксированные версии на 2026-12-10)
- Backend: Python 3.12 (в Docker), Django 6.1, DRF 3.18, SimpleJWT 5.5, drf-spectacular 0.30,
  django-filter, Celery 5.7, Redis 7, PostgreSQL 16.
- ML: PaddleOCR 3.x + PaddlePaddle 3.3 (CPU), OpenCV headless, scikit-learn, pandas, numpy.
  PyMuPDF для PDF → изображения. XGBoost — НЕ ставить до появления данных.
- Frontend: React 19 + TypeScript + Vite 8, Tailwind 4, React Router, TanStack Query,
  React Hook Form + Zod, Axios, Recharts 3.11, lucide-react. shadcn/ui допускается.
- PDF/этикетки: ReportLab (+ встроенные QR/Code128) — без системных зависимостей.
- Хранилище файлов: S3-совместимое (SeaweedFS в dev; MinIO больше не публикует образы в Docker Hub) через django-storages, приватный бакет, presigned URLs.
- Infra: Docker Compose (dev + prod профили), Nginx в prod.

## Структура
```
backend/   config/ (settings/base.py, dev.py, prod.py, test.py), apps/<module>/, ml/, tests/
frontend/  src/{app,components,features,layouts,pages,hooks,services,types,utils,assets}
infrastructure/ docker/, nginx/, scripts/
docs/
```
Склад меняет груз только через `warehouse/services.py`, рейсы — через `trips/services.py`
(статусы рейса — `change_status(via_trip=True)`). Ошибка бизнес-правила = `ValidationError(..., code="...")`
→ в ответе `error.reason`. Загрузки изображений — только через `core/uploads.validate_image`,
выдача файлов — `core/storage.presigned_url`. PDF — `core/pdf.py` (шрифты DejaVu для кириллицы).
Уведомления создаёт только `notifications/services.on_status_event` (вызывается из `change_status`).
Тариф проверяется только через `billing/services.py` (`require_active`, `require_feature`, `check_*_limit`).
Журнал действий пишет только `audit/services.record()` внутри транзакции действия.
Цифры Dashboard/аналитики — только из БД (`analytics/metrics.py`), никаких констант.
Кабинет клиента и трекинг — `apps/tracking` (`access.get_client_membership` для /portal/, никогда staff-членство).
Документы: OCR только предлагает поля, груз создаёт `documents/services.confirm_document` (человек).
`backend/ml` — без Django; качество OCR — `manage.py evaluate_ocr <папка>` на реальных образцах.
Frontend: страницы грузятся лениво по разделам (`app/routes.tsx`), vendor-чанки в `vite.config.ts`.

Django-приложения: accounts, organizations, customers, shipments (вкл. packages, статусы),
warehouse, trips, documents, tracking, notifications, analytics, billing, audit.
Отдельное приложение создаётся только когда у него есть свои модели/эндпоинты.

## Обязательные правила
1. **Tenant isolation на backend.** Каждая бизнес-модель наследует
   `apps.organizations.models.OrganizationScopedModel`. Вьюсеты наследуют
   `apps.organizations.viewsets.OrganizationScopedViewSet` (или `OrganizationScopedMixin` + нужные mixins):
   queryset фильтруется по организации, `perform_create` проставляет её. Текущее членство —
   `apps.organizations.tenancy.get_membership(request)` (заголовок `X-Organization` при нескольких компаниях).
   Никогда не брать organization_id из тела запроса. Чужой объект → 404.
   Для каждого нового эндпоинта — тест «компания B не видит/не меняет данные компании A».
2. **RBAC**: роли OWNER, MANAGER, WAREHOUSE, DISPATCHER, CLIENT на `Membership`.
   Права — `OrganizationRolePermission` с `required_roles` / `action_roles` во view; матрица в `docs/security.md`. CLIENT не имеет доступа к /api/v1/ внутренней панели — только /api/v1/portal/.
3. **Статусы** меняются только через сервис (`shipments/services.py::change_status`),
   который проверяет таблицу переходов и пишет `StatusEvent` в той же транзакции.
4. **Бизнес-логика — в `services.py`**, не во views/serializers.
5. Деньги — `DecimalField` + валюта (KGS/KZT/UZS/USD/CNY). Никаких float.
6. Единицы: размеры — **см**, вес — **кг**, объём — **м³** (`L*W*H/1_000_000`, 3 знака).
7. Даты в БД — UTC, `TIME_ZONE="Asia/Bishkek"` для отображения.
8. Публичный трекинг — только по случайному токену (`secrets.token_urlsafe(24)`), rate limit.
9. Документы — приватное хранилище, выдача только через проверку прав + presigned URL с коротким TTL.
10. OCR **никогда** не создаёт/меняет груз без подтверждения пользователя.
11. ML-метрики — только на реальном отложенном тест-сете. Синтетика помечается как синтетика.
12. Не хранить секреты в git; `.env` в `.gitignore`, шаблон — `.env.example`.
13. Демо-данные — только через `manage.py seed_demo`, организация с флагом `is_demo=True`.
14. Файлы < ~400 строк; модули маленькие.
15. Нет кнопок-заглушек и TODO в критичных местах. Нет захардкоженных цифр на Dashboard.

## Команды
```
cp .env.example .env && docker compose up -d --build   # dev-стек без OCR (migrate + bucket автоматически)
docker compose --profile ocr up -d --build             # + ocr-worker (PaddleOCR)
docker compose exec backend python manage.py createsuperuser
docker compose exec backend pytest                     # backend-тесты (всегда config.settings.test)
docker compose exec backend ruff check . && docker compose exec backend ruff format --check .
docker compose exec frontend npm test && docker compose exec frontend npm run typecheck
curl localhost:8000/api/v1/health/                     # db, redis, storage
docker compose exec backend python manage.py seed_demo  # демо-компания (--reset пересоздать)
# prod: docs/deployment.md (docker-compose.prod.yml, .env.prod, backup.sh / restore.sh)
```
Swagger: http://localhost:8000/api/docs/. Frontend ходит в API через Vite-прокси `/api`.

В облачном контейнере Claude: docker-демон запускать в фоне (`sudo dockerd`), а сборка идёт
через HTTPS-прокси — для этого локальный `docker-compose.override.yml` (в .gitignore) с
`network: host`, build-args прокси и build-secret `extra_ca` (Dockerfile-ы его поддерживают).

## Тесты
`docker compose exec -u root backend python manage.py makemigrations` — в контейнере пользователь app не может писать в смонтированный код.
pytest + pytest-django + factory_boy. Обязательные классы тестов: межорганизационный доступ,
права ролей, переходы статусов, рейсы (двойное назначение), загрузка файлов, OCR без авто-создания,
идемпотентность уведомлений. Этап не считается завершённым, если тесты красные.

## Отчёт после каждой фазы
PHASE / CREATED / MODIFIED / DATABASE / API / TESTS / RESULT / ISSUES / NEXT.

## Git
Ветка на каждую фазу (`phase-1-foundation` …), PR в main. Коммиты на английском, кратко.
