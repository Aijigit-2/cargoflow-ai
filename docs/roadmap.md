# CargoFlow AI — план разработки

Ориентир: 1 разработчик, ~12 недель. Если не успеваем — режем AI и аналитику, а не ядро.

## Приоритет для диплома
**Must (защита невозможна без этого):** PHASE 1–5 + клиентский трекинг по ссылке + Dashboard на реальных данных + Docker + тесты изоляции.
**Should:** клиентский кабинет, in-app + email уведомления, базовая аналитика, тарифы с ручной активацией.
**Won't (MVP):** Telegram, ML-классификатор без данных, прогноз задержек, платежи, мобильные приложения.

## Фазы

| Фаза | Неделя | Результат (критерий готовности) |
|---|---|---|
| 0. Аудит | 0 | CLAUDE.md, архитектура, план ✅ |
| 1. Foundation ✅ | 1 | `docker compose up` поднимает backend, frontend, Postgres, Redis, MinIO; `/api/v1/health/` проверяет БД и Redis; pytest и vitest зелёные; CI в GitHub Actions |
| 2. Auth + multi-tenancy ✅ | 2 | Регистрация компании, логин, refresh-cookie, роли, приглашение сотрудника; тест: org A не видит org B |
| 3. Core operations ✅ | 3–4 | Клиенты, грузы, места, статусы + история, поиск/фильтры/пагинация; UI таблиц и форм |
| 4. Warehouse + Trips ✅ | 5–6 | Приём на склад (вес, размеры, фото, повреждение), рейсы, назначение, расчёт веса/объёма, отправка/прибытие меняют статусы, PDF-манифест, этикетка с QR |
| 5. Documents + OCR ✅ (замер CER/WER — после сбора реальных образцов) | 7–8 | Загрузка с валидацией, приватное хранение, OCR-воркер, правила классификации, извлечение полей с confidence, экран проверки, подтверждение → груз; замер CER/WER на реальных образцах |
| 6. Client portal ✅ | 9 | Кабинет клиента + публичная страница по токену, rate limit, отключение владельцем |
| 7. Notifications + Analytics ✅ | 10 | Celery-уведомления (in-app, email) с dedup; KPI и графики из БД |
| 8. Subscriptions ✅ | 10 | Plan/Subscription/trial/лимиты, ручная активация |
| 9. Quality + Production ✅ (деплой на реальный VPS — владельцем, по docs/deployment.md) | 11 | Security review, оптимизация запросов, prod-compose + Nginx, бэкапы, деплой на VPS |
| Пилот + диплом | 12 | Демо-сценарий, seed_demo, пояснительная записка |

## PHASE 1 — что именно будет сделано
1. `backend/`: Django 6.1 проект `config` с settings base/dev/prod/test, env через `django-environ`,
   JSON-логирование, DRF, единый формат ошибок, drf-spectacular (`/api/docs/`), `/api/v1/health/`.
2. Пустые каркасы apps только для `accounts`, `organizations` (остальные — в своих фазах).
3. `requirements/base.txt`, `dev.txt`, `prod.txt`, `ml.txt` (ml — только для OCR-образа).
4. `frontend/`: Vite + React + TS + Tailwind 4, дизайн-токены (палитра из ТЗ), Router, Query-клиент,
   Axios-инстанс, layout-заготовка, страница статуса системы, читающая `/api/v1/health/`.
5. `docker-compose.yml` (dev): backend, frontend, postgres, redis, minio, celery-worker; healthchecks.
6. `.env.example`, `.gitignore`, `.dockerignore`, README с командами.
7. Тесты: pytest (health, настройки), vitest (рендер приложения). GitHub Actions: lint + тесты.

## Параллельно (не код, но важно для диплома и продукта)
- Интервью с 3–5 экспедиторами в Бишкеке (Дордой, Ош-базар, карго из Китая): как ведут учёт, какие документы.
- Собрать 30–50 реальных (обезличенных) документов: инвойсы, упаковочные листы, накладные — для OCR-оценки.
