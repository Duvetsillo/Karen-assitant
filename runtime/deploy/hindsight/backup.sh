#!/bin/sh
# Run on the Docker guest. Contains only this stack's data; never stops PostgreSQL.
set -eu
cd /opt/karen-hindsight
umask 077
mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
docker compose exec -T db pg_dump -U hindsight -d hindsight -Fc > "backups/$stamp.dump.tmp"
test -s "backups/$stamp.dump.tmp"
mv "backups/$stamp.dump.tmp" "backups/$stamp.dump"
sha256sum "backups/$stamp.dump" > "backups/$stamp.dump.sha256"
docker compose exec -T db pg_restore --list < "backups/$stamp.dump" > /dev/null
python3 /opt/karen-hindsight/backup_browser.py "backups/$stamp.browser"
# No automatic deletion. Copy verified dumps to a separately verified destination.
printf '%s\n' "backups/$stamp.dump"
