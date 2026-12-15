"""Pytest fixtures providing isolated per-test SQLite DB, local storage, and AsyncClient."""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest_asyncio

from app.core.config import get_settings
from app.core.database import init_db, reset_engine_state


@pytest_asyncio.fixture
async def api_client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    """Yield an AsyncClient backed by an isolated per-test SQLite DB and storage dir."""
    db_file = tmp_path / "test_ai_hiring.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    os.environ["APP_ENV"] = "test"
    os.environ["LLM_PROVIDER"] = "mock"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    os.environ["LOCAL_STORAGE_PATH"] = str(upload_dir)
    os.environ["JUDGE0_ENABLED"] = "false"

    get_settings.cache_clear()
    reset_engine_state()
    await init_db()

    from app.main import create_app

    test_app = create_app()
    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    reset_engine_state()
    get_settings.cache_clear()


def build_minimal_pdf(text: str) -> bytes:
    """Create a minimal valid %PDF-1.4 payload containing readable text for tests."""
    safe = text.replace("(", "[").replace(")", "]")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1", errors="ignore")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode() + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    header = b"%PDF-1.4\n"
    body = b"".join(objects)
    trailer = b"trailer << /Root 1 0 R >>\n%%EOF\n"
    return header + body + trailer
