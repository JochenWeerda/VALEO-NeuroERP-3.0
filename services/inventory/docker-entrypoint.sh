#!/usr/bin/env sh
set -e

echo "🚀 Inventory Service Starting..."

# Warte auf PostgreSQL
if [ -n "${INVENTORY_DATABASE_URL}" ]; then
  echo "⏳ Warte auf PostgreSQL..."
  for i in $(seq 1 30); do
    if pg_isready -h postgres -p 5432 -U valeo_dev 2>/dev/null; then
      echo "✅ PostgreSQL ist bereit!"
      break
    fi
    echo "   Versuch $i/30..."
    sleep 2
  done
  
  # Kein eigenes Schema: Tabellen und Zeilenschutz legt die Backend-Kette an (31.12.2026).
else
  echo "ℹ️  INVENTORY_DATABASE_URL nicht gesetzt."
fi

echo "🌐 Starte Server..."
exec "$@"



