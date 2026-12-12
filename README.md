# TalentScout AI

Evidence-driven intelligence. Smarter hiring decisions.

This initialization includes a React status page and a FastAPI health endpoint.
The agent modules are empty placeholders. No external accounts or credentials are required.

## Local setup (PowerShell)

Use Node 22.16+ and Python 3.13. Start both terminals in the repository root.

### Terminal 1 - API

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check http://127.0.0.1:8000/api/health for `{"status":"ok"}`.

### Terminal 2 - frontend

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173. The page checks the API on load, every 30 seconds
and when you select **Check again**. Stop the API and check again to see
the unreachable state. Restart it to restore the connection.

## Configuration

Defaults work locally. To override them, copy the relevant .env.example to
.env in the same directory and restart the server.

- Frontend VITE_API_BASE_URL is the API origin without /api. Vite exposes
  VITE_ variables to the browser. Never place secrets there.
- Backend ALLOWED_ORIGINS is a JSON array of frontend origins including
  scheme and port. Keep any future Gemini and Adzuna keys in backend/.env.
- Tailwind v4 runs through @tailwindcss/vite. Theme colors are in
  frontend/src/index.css. The local shadcn-style button lives in components/ui.

## Verification

From backend run `.\.venv\Scripts\python.exe -m pytest -q` and
`.\.venv\Scripts\python.exe -m pip check`.
From frontend run `npm.cmd run build` for type checking and a production build.
