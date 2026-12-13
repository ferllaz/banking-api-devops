
#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

COMPOSE=(
    docker compose
    --env-file "$PROJECT_DIR/.env"
    -f "$PROJECT_DIR/docker-compose.prod.yml"
)
яё
NEW_SHA="${1:-}"

# Проверяем SHA нового Docker-образа
if [[ ! "$NEW_SHA" =~ ^[0-9a-f]{40}$ ]]; then
    echo "Usage: bash deploy/deploy.sh <40-character-commit-sha>"
    exit 1
fi

# Проверяем наличие настроек сервера
if [[ ! -f "$PROJECT_DIR/.env" ]]; then
    echo "ERROR: .env file not found"
    exit 1
fi

set -a
source "$PROJECT_DIR/.env"
set +a

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${POSTGRES_USER:=banking}"
: "${POSTGRES_DB:=banking}"
: "${HTTP_PORT:=8081}"
# Авторизация в GitHub Container Registry
: "${GHCR_USERNAME:=ferllaz}"
: "${GHCR_TOKEN:?GHCR_TOKEN is required}"

printf '%s' "$GHCR_TOKEN" | docker login ghcr.io \
    --username "$GHCR_USERNAME" \
    --password-stdin

unset GHCR_TOKEN
# Авторизация в GitHub Container Registry
: "${GHCR_USERNAME:=ferllaz}"
: "${GHCR_TOKEN:?GHCR_TOKEN is required}"

printf '%s' "$GHCR_TOKEN" | docker login ghcr.io \
    --username "$GHCR_USERNAME" \
    --password-stdin

unset GHCR_TOKEN

CURRENT_SHA_FILE="$PROJECT_DIR/.current_sha"
BACKUP_DIR="$PROJECT_DIR/backups"

PREV_SHA=""

if [[ -f "$CURRENT_SHA_FILE" ]]; then
    PREV_SHA="$(cat "$CURRENT_SHA_FILE")"
fi

mkdir -p "$BACKUP_DIR"

echo "================================"
echo "Starting deployment: $NEW_SHA"
echo "Previous release: ${PREV_SHA:-none}"
echo "================================"

# 1. Запускаем PostgreSQL
"${COMPOSE[@]}" up -d db

# 2. Ждём готовности PostgreSQL
DB_READY=false

for attempt in {1..30}; do
    DB_STATUS="$(docker inspect \
        --format '{{.State.Health.Status}}' \
        banking-prod-db 2>/dev/null || true)"

    if [[ "$DB_STATUS" == "healthy" ]]; then
        DB_READY=true
        break
    fi

    echo "Waiting for PostgreSQL: $attempt/30"
    sleep 2
done

if [[ "$DB_READY" != true ]]; then
    echo "ERROR: PostgreSQL is not healthy"
    exit 1
fi

# 3. Создаём резервную копию базы
BACKUP_FILE="$BACKUP_DIR/db_$(date +%Y%m%d_%H%M%S).sql"

echo "Creating database backup..."

if ! "${COMPOSE[@]}" exec -T db \
    sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' \
    > "$BACKUP_FILE"; then
    rm -f "$BACKUP_FILE"
    echo "ERROR: Database backup failed"
    exit 1
fi

if [[ ! -s "$BACKUP_FILE" ]]; then
    echo "ERROR: Backup file is empty"
    exit 1
fi

echo "Backup created: $BACKUP_FILE"

# 4. Миграции
# Сейчас проект использует SQLAlchemy create_all().
# Alembic пока не подключён.

echo "Database migration step: not configured yet"

# 5. Создаём новую версию приложения
deploy_release() {
    local SHA="$1"

    echo "Pulling image: $SHA"

    IMAGE_TAG="$SHA" "${COMPOSE[@]}" pull api || return 1

    echo "Starting new containers..."

    IMAGE_TAG="$SHA" "${COMPOSE[@]}" up -d || return 1

    # Обновляем DNS-привязку Nginx к контейнеру API
    "${COMPOSE[@]}" restart nginx || return 1
}

# 6. Проверяем доступность API
check_health() {
    local URL="http://127.0.0.1:${HTTP_PORT}/health"

    for attempt in {1..10}; do
        if curl -fsS "$URL" >/dev/null 2>&1; then
            echo "Health check successful"
            return 0
        fi

        echo "Health check: $attempt/10"
        sleep 5
    done

    return 1
}

# 7. Деплой новой версии
if deploy_release "$NEW_SHA" && check_health; then

    printf '%s\n' "$NEW_SHA" > "$CURRENT_SHA_FILE.tmp"
    mv "$CURRENT_SHA_FILE.tmp" "$CURRENT_SHA_FILE"

    echo "Deployment successful: $NEW_SHA"

    # Удаляем только неиспользуемые образы
    docker image prune -f

    exit 0
fi

# 8. При ошибке возвращаем предыдущую версию
echo "ERROR: New deployment failed"

if [[ -n "$PREV_SHA" ]]; then

    echo "Rolling back to: $PREV_SHA"

    if deploy_release "$PREV_SHA" && check_health; then
        echo "Rollback successful: $PREV_SHA"
    else
        echo "CRITICAL: Rollback failed"
    fi

else
    echo "No previous release available for rollback"
fi

exit 1
