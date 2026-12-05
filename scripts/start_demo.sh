#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -f ".env" ]; then
  cp .env.example .env
  python3 -c "from pathlib import Path; p=Path('.env'); p.write_text(p.read_text(encoding='utf-8').replace('DATABASE_URL=postgresql://vinai:vinai_dev_pass@postgres:5432/vinai','DATABASE_URL='), encoding='utf-8')"
  echo "[VIN.AI] Создан .env из .env.example (SQLite режим)."
fi

if [ "${1:-}" = "--reset-db" ]; then
  rm -f backend/data/vinai.db backend/data/vinai.db-shm backend/data/vinai.db-wal
  echo "[VIN.AI] База backend/data/vinai.db очищена перед демо."
fi

echo "[VIN.AI] Запуск Backend (FastAPI + MCP Gateway) на http://127.0.0.1:8000 ..."
uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
BACK_PID=$!

cleanup() {
  echo ""
  echo "[VIN.AI] Остановка серверов..."
  kill "$BACK_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for i in $(seq 1 25); do
  if curl -sf http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

echo "[VIN.AI] Health check:"
curl -s http://127.0.0.1:8000/api/v1/health
echo ""

cd "$ROOT_DIR/frontend"
if [ ! -d "node_modules" ]; then
  npm install --no-audit --no-fund
fi

if [ -d ".next" ] && [ "${1:-}" != "--dev" ]; then
  echo "[VIN.AI] Запуск Frontend (production build) на http://localhost:3000 ..."
  npm run start
else
  echo "[VIN.AI] Запуск Frontend (dev) на http://localhost:3000 ..."
  npm run dev
fi
