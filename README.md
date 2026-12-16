# Karya — Your AI Action Desk

Karya turns a confusing notice, decision letter, or real-life administrative situation into a case you can act on. It was built for VibeCode Arena.

**Input → Understand → Action Plan → Generate → Track**

- Paste a document or describe a situation. Optionally attach the original file for reference.
- Review deadlines, required information, obligations, next steps, and questions to ask. The Action Desk flags missing information and shows source excerpts where available.
- Track deadlines and prioritized actions from the case workspace and dashboard.
- Generate a reply, email, appeal, application, or formal letter. Edit the draft before saving or using it.

The Arena export uses rules to extract information from source text and templates to compose drafts. It runs without an AI API key. Attachments are stored for reference, so paste the relevant text for analysis.

Karya is an informational tool for organizing cases and planning next steps. Verify important details with the issuing organization or an appropriate professional before acting.

## Run locally

Requires Python 3.10+ and Node.js 20+. The backend uses FastAPI, SQLAlchemy, SQLite, and Alembic. The frontend uses React and Vite.

In PowerShell, start the backend from the repository root:

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL = 'sqlite:///./karya.db'
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In a second terminal at the repository root, start the frontend:

```powershell
Set-Location frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5000
```

Open [Karya locally](http://127.0.0.1:5000). The API reference is available at [FastAPI Docs](http://127.0.0.1:8000/docs). For macOS and Linux, see [README-VIBECODE.md](README-VIBECODE.md).

The export stores case text and attachments in SQLite and has no user authentication. Use sample data when sharing a demo.
