# Flat Watcher

Проверяет ЦИАН и Авито каждые 10 минут через GitHub Actions. Фильтры: аренда, Москва и примерно 10 км от МКАД, 1–2 комнаты, до 50 000 ₽. Отправляет фото, цену, адрес, описание и ссылку в Telegram.

## Бесплатный запуск через GitHub Actions

### 1. Подготовить Telegram

1. Оба получателя открывают бота и нажимают **Start**.
2. Каждый узнаёт числовой Telegram ID через `@userinfobot`.
3. Сохраните два ID через запятую, например `123456789,987654321`.

### 2. Создать репозиторий

1. Зарегистрируйтесь на https://github.com/.
2. Создайте **Public** repository, например `flat-watcher`.
3. Распакуйте архив и загрузите в корень репозитория всё содержимое папки `flat-watcher`, включая `.github`.

Через командную строку:

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/USERNAME/flat-watcher.git
git push -u origin main
```

### 3. Добавить секреты

Репозиторий → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.

Создайте:

- `TELEGRAM_BOT_TOKEN` — токен бота.
- `TELEGRAM_CHAT_IDS` — два числовых ID через запятую.

### 4. Разрешить запись состояния

**Settings** → **Actions** → **General** → **Workflow permissions** → **Read and write permissions** → **Save**.

### 5. Первый запуск

1. Откройте **Actions**.
2. Выберите **Flat watcher**.
3. Нажмите **Run workflow**.

Первый запуск только запоминает существующие объявления. Последующие запуски отправляют новые. Расписание запускается автоматически каждые 10 минут.

## Важно

- Репозиторий публичный, но Telegram-токен и chat ID хранятся в закрытых GitHub Secrets.
- `data/watcher.json` содержит только ID уже просмотренных объявлений.
- GitHub может задерживать запланированные задачи.
- ЦИАН и Авито могут менять разметку или включать антибот-защиту.
- Радиус МКАД аппроксимирован; возможна погрешность в несколько километров.

## Локальный Docker-запуск

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f --tail=100
```

Для постоянного Docker-запуска установите `RUN_ONCE=false`.
