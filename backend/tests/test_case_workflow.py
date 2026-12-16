"""Run from backend: python -m unittest discover -s tests -v (requires httpx)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from database import get_session
from main import app


class CaseWorkflowTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db_url = "sqlite:///" + (Path(folder.name) / "smoke.db").as_posix()
        with patch.dict(os.environ, DATABASE_URL=db_url):
            subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        engine = create_async_engine(db_url.replace("sqlite:", "sqlite+aiosqlite:", 1))
        self.addAsyncCleanup(engine.dispose)
        sessions = async_sessionmaker(engine, expire_on_commit=False)

        async def isolated_session():
            async with sessions() as session:
                yield session

        app.dependency_overrides[get_session] = isolated_session
        self.addCleanup(app.dependency_overrides.pop, get_session)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def create_case(self, source):
        response = await self.client.post("/api/cases", data={
            "title": "Sample notice", "input_mode": "pasted_document_text", "source_text": source,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["case"]

    async def test_dashboard_and_relative_deadline(self):
        response = await self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["dashboard"]["active_cases"], [])
        case = await self.create_case("Submit the form within two weeks of the notice dated 1 December 2026.")
        self.assertEqual([d["due_on"] for d in case["deadlines"]], ["2026-12-15"])

    async def test_restrictions_and_invalid_date(self):
        case = await self.create_case("Do not submit the form by 31 February 2027.")
        self.assertEqual(case["actions"], [])
        self.assertEqual(case["deadlines"], [])
        sections = {s["section_name"]: s for s in case["sections"]}
        self.assertIn("Do not submit", sections["obligations_and_requirements"]["content"])
        self.assertIn("31 February 2027", sections["uncertainties"]["content"])

    async def test_source_edit_preserves_manual_work(self):
        case = await self.create_case("Submit the form by 10 December 2026.")
        url = f"/api/cases/{case['id']}"
        manual = await self.client.post(url + "/deadlines", json={"label": "Call office", "due_on": "2026-12-05"})
        manual.raise_for_status()
        manual_id = manual.json()["deadline"]["id"]
        action = await self.client.post(url + "/actions", json={"description": "Keep a copy", "priority": "low"})
        action.raise_for_status()
        updated = await self.client.patch(url, json={"source_text": "Send the certificate by 20 December 2026."})
        updated.raise_for_status()
        case = (await self.client.get(url)).json()["case"]
        self.assertEqual({d["due_on"] for d in case["deadlines"]}, {"2026-12-05", "2026-12-20"})
        self.assertIn(manual_id, [d["id"] for d in case["deadlines"]])
        self.assertEqual({a["description"] for a in case["actions"]}, {"Keep a copy", "Send the certificate by 20 December 2026."})
