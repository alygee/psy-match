#!/usr/bin/env sh
# Восстановление PostgreSQL из копии backup.sh. ПЕРЕЗАПИСЫВАЕТ текущие данные.
# Использование: infra/scripts/restore.sh backups/psychology-YYYYMMDDTHHMMSSZ.dump
set -eu

FILE="${1:?usage: restore.sh <dump-file>}"
ENV_FILE="${ENV_FILE:-.env.production}"
COMPOSE="docker compose --env-file $ENV_FILE -f infra/compose.prod.yaml"

printf 'Восстановить %s и ПЕРЕЗАПИСАТЬ текущую базу? Введите yes: ' "$FILE"
read -r answer
[ "$answer" = "yes" ] || { echo "отменено"; exit 1; }

$COMPOSE stop backend jobs frontend
$COMPOSE exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' < "$FILE"
$COMPOSE up -d backend jobs frontend
echo "restored from $FILE"
