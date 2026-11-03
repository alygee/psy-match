#!/usr/bin/env sh
# Резервная копия PostgreSQL в формате pg_dump custom.
# Использование: infra/scripts/backup.sh [каталог]   (по умолчанию ./backups)
# Хранить копии вне сервера и шифровать: в них персональные данные клиентов.
set -eu

DIR="${1:-./backups}"
ENV_FILE="${ENV_FILE:-.env.production}"
COMPOSE="docker compose --env-file $ENV_FILE -f infra/compose.prod.yaml"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
FILE="$DIR/psychology-$STAMP.dump"

mkdir -p "$DIR"
umask 077
$COMPOSE exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner' > "$FILE"
# Проверка, что архив читается.
$COMPOSE exec -T postgres pg_restore --list < "$FILE" > /dev/null
echo "backup: $FILE ($(wc -c < "$FILE") bytes)"

# Фото психологов (volume media-data).
MEDIA_FILE="$DIR/media-$STAMP.tar.gz"
$COMPOSE exec -T backend tar -czf - -C /app/media . > "$MEDIA_FILE"
echo "backup: $MEDIA_FILE ($(wc -c < "$MEDIA_FILE") bytes)"

# Удалить локальные копии старше 14 дней.
find "$DIR" \( -name 'psychology-*.dump' -o -name 'media-*.tar.gz' \) -mtime +14 -delete
