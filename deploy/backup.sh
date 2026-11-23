#!/bin/sh
# Copia de seguridad diaria de PostgreSQL. Borra las de más de BACKUP_DIAS días.
set -e
FECHA=$(date +%Y-%m-%d_%H%M)
export PGPASSWORD="$POSTGRES_PASSWORD"
pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "/backups/agrovalle_$FECHA.dump"
find /backups -name 'agrovalle_*.dump' -mtime +"${BACKUP_DIAS:-30}" -delete
echo "Copia creada: agrovalle_$FECHA.dump"
