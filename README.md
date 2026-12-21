# Quant Dashboard

A read-only dashboard over two personal quant research apps: a US-equity app (Phoenix) and a KRX app (python-stock).
Both apps already write their state (forward tests, paper ledgers, preregistered hypotheses, systemd jobs) to JSON/CSV/SQLite files.
This project reads those files and shows them in one place. It never writes to them and has no order path.

The main question it answers is **"Has anything passed validation?"** Every strategy carries a verdict
(passed / accumulating / no edge yet / failed / rejected) computed only from prospective (post-registration) results, never backtests.

## Layout

```
backend/    FastAPI, read-only API (/api/overview, /api/us, /api/kr, /api/system)
  app/sources/    one reader per data source (files, sqlite opened mode=ro, systemctl show)
  app/services/   findings + validation verdicts (the judgement rules live here, not in the UI)
frontend/   React + TypeScript + Vite, react-query, recharts
deploy/     systemd user unit
```

The backend also serves the built frontend (`frontend/dist`), so production is one process on one port.

## Run

```bash
# backend
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
QD_PHOENIX_ROOT=~/phoenix_ai_core_mvp QD_STOCK_ROOT=~/python-stock \
  .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080

# frontend (dev server with /api proxy to :8080)
cd frontend && npm ci && npm run dev
# production build, served by the backend
npm run build
```

As a service (user scope, survives logout with `loginctl enable-linger`):

```bash
cp deploy/quant-dashboard.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now quant-dashboard
```

| env | default | |
|---|---|---|
| `QD_PHOENIX_ROOT` | `~/phoenix_ai_core_mvp` | US app root |
| `QD_STOCK_ROOT` | `~/python-stock` | KR app root |
| `QD_FRONTEND_DIST` | `frontend/dist` | built UI |
| `QD_CACHE_TTL` | `60` | seconds to cache each API bundle |

There is no authentication. Expose it only on a trusted LAN or behind a VPN such as Tailscale.

## Tests

```bash
cd backend && .venv/bin/pytest -q && .venv/bin/ruff check .
cd frontend && npm run build
```

The tests build a small fake data tree (`backend/tests/conftest.py`), so they run without the real apps. CI runs both jobs on every push.
