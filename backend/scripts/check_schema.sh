#!/usr/bin/env bash
# Proves the Alembic migrations produce exactly the schema in db/schema.sql.
#
# 1. Loads db/schema.sql into one empty scratch database.
# 2. Runs `alembic upgrade head` on another.
# 3. Dumps both schemas and diffs them (ignoring Alembic's own bookkeeping table).
# 4. Runs `alembic check` to confirm the SQLAlchemy models match the migrated DB.
#
# Needs local Postgres running (pg_isready). Run from backend/: ./scripts/check_schema.sh
set -euo pipefail

cd "$(dirname "$0")/.."
REPO_ROOT="$(cd .. && pwd)"
REF_DB=sondera_schema_ref
MIG_DB=sondera_schema_mig
drop_dbs() {
    dropdb --if-exists "$REF_DB" 2>/dev/null
    dropdb --if-exists "$MIG_DB" 2>/dev/null
}

drop_dbs  # in case a previous run was interrupted
TMP="$(mktemp -d)"
trap 'drop_dbs; rm -rf "$TMP"' EXIT

createdb "$REF_DB"
createdb "$MIG_DB"

echo "→ Loading db/schema.sql into $REF_DB"
psql -q -v ON_ERROR_STOP=1 -d "$REF_DB" -f "$REPO_ROOT/db/schema.sql" >/dev/null

echo "→ Running alembic upgrade head on $MIG_DB"
export DATABASE_URL="postgresql+psycopg://localhost/$MIG_DB"
alembic upgrade head >/dev/null 2>&1 || { alembic upgrade head; exit 1; }

dump() {
    pg_dump --schema-only --no-owner --no-privileges --exclude-table=alembic_version "$1" \
        | grep -vE '^(--|SET |SELECT pg_catalog\.set_config|\\(un)?restrict )' \
        | sed '/^$/d'
}
dump "$REF_DB" > "$TMP/ref.sql"
dump "$MIG_DB" > "$TMP/mig.sql"

echo "→ Diffing schemas"
if ! diff -u "$TMP/ref.sql" "$TMP/mig.sql"; then
    echo "✗ Migration schema does NOT match db/schema.sql (diff above: - schema.sql, + migrations)"
    exit 1
fi
echo "✓ Migrations match db/schema.sql ($(grep -c '^CREATE TABLE' "$TMP/ref.sql") tables)"

echo "→ Checking models against migrated DB (alembic check)"
alembic check
echo "✓ Models match the database"
