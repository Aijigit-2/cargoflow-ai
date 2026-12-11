# Развёртывание на VPS

Один сервер, Docker Compose, Nginx с TLS. Проверено локально на сборке `docker-compose.prod.yml`
с самоподписанным сертификатом (health, SPA, статика админки, подписанные ссылки на файлы, бэкап и восстановление).
На реальный VPS проект не выкладывался — это делает владелец проекта.

## 1. Сервер

- Ubuntu 24.04 LTS, 2 vCPU / 4 ГБ RAM / 40 ГБ SSD — без OCR. С `ocr-worker` (PaddleOCR) — 4 ГБ RAM минимум,
  лучше 8 ГБ: модель занимает ~1–1,5 ГБ памяти.
- Открыть наружу только 22, 80, 443 (`ufw allow OpenSSH && ufw allow 80,443/tcp && ufw enable`).
- Docker Engine + compose plugin: https://docs.docker.com/engine/install/ubuntu/
- Вход по SSH-ключу, `PasswordAuthentication no`.

## 2. DNS

Две A-записи на IP сервера:
- `DOMAIN` — приложение (например `cargo.example.kg`);
- `FILES_DOMAIN` — подписанные ссылки на приватные файлы (например `files.cargo.example.kg`).
  Браузер открывает фото и документы по коротким подписанным ссылкам; Nginx передаёт их в хранилище,
  сохраняя `Host`, поэтому подпись S3 остаётся верной.

## 3. Код и настройки

```bash
sudo mkdir -p /opt/cargoflow && sudo chown $USER /opt/cargoflow
git clone https://github.com/Aijigit-2/cargoflow-ai.git /opt/cargoflow && cd /opt/cargoflow
cp .env.prod.example .env.prod && chmod 600 .env.prod
```

Заполнить в `.env.prod` все значения. Секреты генерировать так:
`python3 -c "import secrets; print(secrets.token_urlsafe(50))"` — отдельно для `DJANGO_SECRET_KEY`,
`JWT_SIGNING_KEY`, `POSTGRES_PASSWORD` (и в `DATABASE_URL`), `S3_SECRET_KEY`.
Обязательно: `EMAIL_URL` с настоящим SMTP (`check --deploy` не пропускает консольную почту),
`DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, `S3_PUBLIC_ENDPOINT_URL=https://FILES_DOMAIN`.

`NUM_PROXIES=1` — перед Django ровно один прокси (Nginx). Nginx перезаписывает `X-Forwarded-For`,
поэтому подделать IP для лимитов (вход, публичный трекинг) нельзя.

## 4. TLS-сертификат (certbot на хосте)

Первый выпуск — до запуска Nginx, в режиме standalone (порт 80 свободен):

```bash
sudo apt install certbot
sudo certbot certonly --standalone -d cargo.example.kg -d files.cargo.example.kg
```

Один сертификат на оба имени лежит в `/etc/letsencrypt/live/<DOMAIN>/`. Продление — через webroot,
который Nginx отдаёт по `/.well-known/acme-challenge/`:

```bash
sudo mkdir -p /var/www/certbot
sudo certbot reconfigure --cert-name cargo.example.kg --authenticator webroot --webroot-path /var/www/certbot
# после продления перечитать сертификат:
echo '0 4 * * * root certbot renew --quiet --deploy-hook "docker exec cargoflow-prod-nginx-1 nginx -s reload"' \
  | sudo tee /etc/cron.d/certbot-cargoflow
```

## 5. Запуск

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
# с распознаванием документов (отдельный тяжёлый образ):
docker compose -f docker-compose.prod.yml --env-file .env.prod --profile ocr up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.prod exec backend python manage.py check --deploy
docker compose -f docker-compose.prod.yml --env-file .env.prod exec backend python manage.py createsuperuser
curl https://cargo.example.kg/api/v1/health/
```

При старте контейнер `backend` сам применяет миграции, создаёт бакет и собирает статику (`backend/start-prod.sh`).
Наружу открыт только Nginx (80/443); PostgreSQL, Redis и хранилище доступны лишь внутри сети Docker.

OCR-модели скачиваются при первом документе в volume `ocr-models` (источник — `PADDLE_PDX_MODEL_SOURCE`).
Без `--profile ocr` загрузка документов работает, PDF с текстовым слоем читаются, а сканы ждут в очереди.

## 6. Обновление

```bash
cd /opt/cargoflow && ./infrastructure/scripts/backup.sh   # сначала бэкап
git pull
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

Nginx находит пересозданные контейнеры через DNS Docker (`resolver 127.0.0.11`), перезапуск не нужен.

## 7. Логи

- Все сервисы пишут в stdout; Docker хранит до 5 файлов × 10 МБ на контейнер (`x-logging`).
- Backend — JSON-строки с `request_id`; тот же id приходит клиенту в заголовке `X-Request-ID`
  и пишется в журнал действий. Поиск по запросу:
  `docker compose -f docker-compose.prod.yml logs backend | grep <request_id>`.
- Доступ Gunicorn и Nginx — в их логах (`logs backend`, `logs nginx`).

## 8. Бэкапы

`infrastructure/scripts/backup.sh` — дамп PostgreSQL (`pg_dump -Fc`) и архив файлов из volume хранилища,
контрольные суммы, хранение `BACKUP_KEEP_DAYS` (14) дней в `BACKUP_DIR` (`./backups`, в .gitignore).

```bash
# каждую ночь в 03:15 по времени сервера
echo '15 3 * * * root cd /opt/cargoflow && ./infrastructure/scripts/backup.sh >> /var/log/cargoflow-backup.log 2>&1' \
  | sudo tee /etc/cron.d/cargoflow-backup
```

Копию папки `backups/` нужно увозить на другой сервер или в облако (rsync / rclone): бэкап на том же диске
не спасает от потери сервера.

### Проверка бэкапа

Восстановление **перезаписывает** базу и файлы, поэтому скрипт требует явный флаг:

```bash
./infrastructure/scripts/restore.sh backups/20261210T031500Z --i-understand-this-overwrites-data
```

Проверять восстановление раз в месяц на отдельном сервере (или копии), а не на рабочем.
Локально проверено: изменение после бэкапа откатилось, сервисы поднялись здоровыми.

## 9. Демо-сервер (необязательно)

Демо-данные в рабочей базе не создаются: `seed_demo` при `DEBUG=False` отказывается работать.
Для отдельного демо-сервера: `python manage.py seed_demo --allow-production --password '<пароль>'`
(компания с флагом `is_demo`, пользователи на домене `.test`, письма им не отправляются).

## 10. Чек-лист перед запуском

- [ ] `.env.prod` заполнен, `chmod 600`, секреты не в git
- [ ] `check --deploy` без ошибок (предупреждение `SECURE_HSTS_PRELOAD` — включать после проверки HTTPS на всех поддоменах)
- [ ] `https://DOMAIN/api/v1/health/` — `ok` для database, redis, storage
- [ ] письмо приглашения доходит (SMTP)
- [ ] фото/документ открываются по ссылке `https://FILES_DOMAIN/...`
- [ ] cron бэкапа и продления сертификата установлен, копия бэкапа уходит с сервера
- [ ] `BILLING_ADMIN_EMAIL` указан — запросы тарифов приходят на почту
