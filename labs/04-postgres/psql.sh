#!/bin/sh
# Run psql against the lab database: your own psql if you have one, otherwise the one in the container.
# Feed SQL files on standard input, so it works either way:
#   labs/04-postgres/psql.sh < labs/04-postgres/schema.sql
#   labs/04-postgres/psql.sh -v rows=500000 < labs/04-postgres/seed.sql
HERE=$(cd "$(dirname "$0")" && pwd)
if [ -n "$LAB_PSQL" ]; then
  exec $LAB_PSQL "${LAB_PG_DSN:-postgresql://lab:lab@127.0.0.1:55432/callhub_lab}" -X "$@"
fi
if command -v psql >/dev/null 2>&1; then
  exec psql "${LAB_PG_DSN:-postgresql://lab:lab@127.0.0.1:55432/callhub_lab}" -X "$@"
fi
exec docker compose -f "$HERE/docker-compose.yml" exec -T db psql "postgresql://lab:lab@localhost:5432/callhub_lab" -X "$@"
