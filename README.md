# CargoFlow AI

B2B SaaS для небольших транспортно-экспедиторских компаний Центральной Азии:
грузы, склад, рейсы, документы и распознавание документов (OCR) с проверкой человеком.

> Статус: все 9 фаз плана выполнены ([docs/roadmap.md](docs/roadmap.md)). Выкладка на сервер: [docs/deployment.md](docs/deployment.md).

## Быстрый старт (Docker)

Нужны Docker и Docker Compose v2.

```bash
cp .env.example .env          # поменяйте секреты (Windows PowerShell: Copy-Item .env.example .env)
docker compose up -d --build  # всё, кроме OCR
docker compose exec backend python manage.py seed_demo   # демо-компания (по желанию)
```

Распознавание документов (`ocr-worker`, образ ~1.5 ГБ) включается отдельно:
`docker compose --profile ocr up -d --build`. Без него загруженные документы ждут в очереди.

Медленный или нестабильный интернет: pip и npm в сборке сами повторяют загрузку (до 10 раз);
если PyPI всё равно не отвечает, укажите зеркало:
`docker compose build --build-arg PIP_INDEX_URL=<зеркало>/simple`.
На Windows держите проект вне OneDrive (например, `C:\dev\cargoflow-ai`): синхронизация мешает Docker.

| Сервис | Адрес |
|---|---|
| Frontend (Vite) | http://localhost:5173 |
| API | http://localhost:8000/api/v1/ |
| Health | http://localhost:8000/api/v1/health/ |
| OpenAPI / Swagger | http://localhost:8000/api/docs/ |
| Django admin | http://localhost:8000/admin/ |
| S3 (SeaweedFS) | http://localhost:8333 |

Миграции и создание S3-бакета выполняются автоматически при старте backend.
Откройте http://localhost:5173/register и зарегистрируйте компанию. Письма (сброс пароля, приглашения)
в dev выводятся в лог: `docker compose logs backend`.

## Кабинет клиента и отслеживание

- Клиента приглашают из его карточки («Личный кабинет клиента» → email). Он входит на том же `/login`
  и попадает в `/portal`: только свои грузы, история статусов и документы, отмеченные «Видно клиенту».
- Публичная ссылка `/t/<токен>` создаётся в карточке груза (или клиентом в кабинете) и открывается без входа:
  только маршрут и статусы. Выключается владельцем в разделе «Команда».

## Уведомления и аналитика

- Смена статуса груза создаёт уведомления (колокольчик) и копию на email. В dev письма печатаются в логе
  `docker compose logs celery-worker`; для реальной отправки задайте `EMAIL_URL` (SMTP) в `.env`.
- Главная страница — Dashboard с периодом (сегодня / неделя / 30 дней / свои даты); «Аналитика» — для
  владельца и менеджера, с выгрузкой грузов в CSV.

## Демо-данные

```
docker compose exec backend python manage.py seed_demo        # --reset, чтобы пересоздать
```

Создаёт вымышленную компанию «CargoFlow Demo» (флаг `is_demo`) с пользователями всех ролей, грузами на всех
этапах, рейсами и документом на проверке. Сценарий показа — [docs/demo-scenario.md](docs/demo-scenario.md).

## Production

Один VPS, Docker Compose, Nginx с TLS, бэкапы — по шагам в [docs/deployment.md](docs/deployment.md).

## Тарифы и подписки

Новая компания получает 14 дней пробного периода на тарифе Business. Оплата — переводом; после поступления денег
администратор платформы записывает её в админке (Подписки → «Записать оплату / активировать») или командой:

```
docker compose exec backend python manage.py activate_subscription <slug-компании> pro --months 1 --ref "номер платежа"
```

Запросы владельцев на смену тарифа приходят на `BILLING_ADMIN_EMAIL`. Цены и лимиты тарифов — гипотезы, меняются в админке.

## OCR (распознавание документов)

Сканы и фото обрабатывает отдельный сервис `ocr-worker` (PaddleOCR, очередь `ocr`); в dev он запускается
с профилем: `docker compose --profile ocr up -d --build`.
PDF с текстовым слоем читаются без OCR. При первом скане worker скачивает модели
(~200 МБ) в том `ocr-models`; источник задаётся `PADDLE_PDX_MODEL_SOURCE`
(`huggingface` | `bos` | `modelscope` | `aistudio`). Поля, найденные OCR, — только
предложение: груз создаётся после проверки человеком на экране «Документы».
Качество на реальных образцах: `python manage.py evaluate_ocr <папка>` (CER/WER).

## Частые команды

```bash
docker compose exec backend python manage.py createsuperuser   # администратор
docker compose exec backend python manage.py migrate            # миграции вручную
docker compose exec backend pytest                              # backend-тесты
docker compose exec backend ruff check . && docker compose exec backend ruff format --check .
docker compose exec frontend npm test                           # frontend-тесты
docker compose exec frontend npm run typecheck
docker compose logs -f backend                                  # логи
docker compose down                                             # остановить (данные сохраняются)
```

`docker compose down -v` удаляет тома с базой и файлами — только если данные не нужны.

## Без Docker (для разработки)

```bash
# backend: нужен Python 3.12+, PostgreSQL и Redis
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements/dev.txt
export DJANGO_SECRET_KEY=dev DATABASE_URL=postgres://USER:PASS@localhost:5432/cargoflow REDIS_URL=redis://localhost:6379/0
python manage.py migrate && python manage.py runserver

# frontend: Node 22+
cd frontend && npm install && npm run dev
```

## Структура

```
backend/          Django 6.1 + DRF (modular monolith)
  config/         настройки (base/dev/test/prod), urls, celery
  apps/core/      health, единый формат ошибок, пагинация, request-id, логирование
  apps/accounts/  пользователь, JWT-вход, сброс пароля, приглашения
  apps/organizations/  компании, роли, изоляция данных
  apps/customers/ клиенты
  apps/shipments/ грузы, места, статусы и история
  tests/
frontend/         React 19 + TypeScript + Vite + Tailwind 4
infrastructure/   Dockerfile-ы, скрипты
docs/             архитектура, план
```

## Документация

- [Архитектура и решения](docs/architecture.md)
- [План разработки](docs/roadmap.md)
- [API](docs/api.md)
- [База данных](docs/database.md)
- [Безопасность и роли](docs/security.md)
- [Развёртывание на VPS, бэкапы, логи](docs/deployment.md)
- [Демо-сценарий (14 шагов)](docs/demo-scenario.md)
- [Правила для разработки](CLAUDE.md)
