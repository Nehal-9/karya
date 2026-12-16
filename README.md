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

On Windows, open PowerShell in the repository root. Install dependencies and start the backend:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-karya.ps1 backend -Setup
```

Keep that window open and run the frontend in a second PowerShell window at the same path:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-karya.ps1 frontend -Setup
```

Use `-Setup` on the first run or after a dependency change. For later starts, omit it. The launcher applies database migrations on startup and keeps case data in `backend/karya.db`. On Windows it calls Python and Node directly, which avoids issues with the virtual environment launcher and `npm.cmd`.

Check the [dashboard API](http://127.0.0.1:8000/api/dashboard) for a JSON response. Keep both PowerShell windows open while using the app.

Open [Karya locally](http://127.0.0.1:5000). The API reference is available at [FastAPI Docs](http://127.0.0.1:8000/docs). For macOS and Linux, see [README-VIBECODE.md](README-VIBECODE.md).

The export stores case text and attachments in SQLite and has no user authentication. Use sample data when sharing a demo.
