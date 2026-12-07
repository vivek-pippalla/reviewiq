#!/bin/bash
# Run inside the release PostgreSQL image. The project config supplies credentials.
set -euo pipefail
umask 077
export PGHOST=postgres PGUSER="$POSTGRES_USER" PGDATABASE="$POSTGRES_DB" PGPASSWORD="$POSTGRES_PASSWORD"
cd /backup
sql() { psql -X -v ON_ERROR_STOP=1 -Atqc "$1"; }
inventory() {
    sql "SELECT DISTINCT file_hash || '  ' || storage_key FROM ingestion_jobs
         WHERE storage_key IS NOT NULL ORDER BY 1"
}
check_entries() {
    while IFS= read -r entry; do
        [[ -z "$entry" || "$entry" =~ ^[0-9a-f]{64}'  '[0-9a-f]{32}\.csv$ ]] || return 1
    done < files.list
}
case "$1" in
backup)
    [[ "$(sql "SELECT count(*) FROM ingestion_jobs WHERE state IN ('queued','running','retry_wait')")" == 0 ]] ||
        { echo 'Pending jobs must finish before backup.' >&2; exit 1; }
    [[ "$(sql "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND backend_type='client backend' AND pid<>pg_backend_pid()")" == 0 ]] ||
        { echo 'Close all other database clients before backup.' >&2; exit 1; }
    sql 'SELECT version_num FROM alembic_version ORDER BY 1' > revision
    pg_dump -Fc --no-owner --no-acl -f database.dump
    inventory > files.list
    check_entries
    mkdir files
    while read -r digest name; do
        [[ -f "/uploads/$name" && ! -L "/uploads/$name" ]]
        cp "/uploads/$name" "files/$name"
    done < files.list
    if [[ -s files.list ]]; then (cd files && sha256sum --status -c ../files.list); fi
    sha256sum database.dump revision files.list > SHA256SUMS.partial
    mv SHA256SUMS.partial SHA256SUMS
    ;;
restore)
    # Compare fixed filenames. Never interpret paths supplied by a checksum manifest.
    sha256sum database.dump revision files.list | cmp - SHA256SUMS
    check_entries
    if [[ -s files.list ]]; then (cd files && sha256sum --status -c ../files.list); fi
    [[ "$(sql "SELECT to_regclass('public.alembic_version') IS NULL")" == t ]]
    pg_restore --exit-on-error --single-transaction --no-owner --no-acl -d "$PGDATABASE" database.dump
    sql 'SELECT version_num FROM alembic_version ORDER BY 1' | cmp - revision
    inventory | cmp - files.list
    chown 10001:10001 /uploads
    chmod 700 /uploads
    while read -r digest name; do
        install -m 600 -o 10001 -g 10001 "files/$name" "/uploads/$name"
    done < files.list
    if [[ -s files.list ]]; then (cd /uploads && sha256sum --status -c /backup/files.list); fi
    ;;
*) exit 2 ;;
esac
