"""Pytest fixtures: session-scoped TestClient (so MCP StreamableHTTP lifespan runs once) with per-test clean state."""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def _session_app():
    tmp_dir = Path(tempfile.mkdtemp(prefix="pocket_sync_test_"))
    os.environ["DATA_DIR"] = str(tmp_dir)
    os.environ["ADMIN_USERNAME"] = "admin"
    os.environ["UI_PASSWORD"] = "test-password-123"
    os.environ["ADMIN_TOKEN"] = "secret-admin-token"
    os.environ["UPDATE_CHECK"] = "false"
    os.environ["VOICE_ID"] = "false"
    os.environ["OBSIDIAN_DIR"] = str(tmp_dir / "vault")

    import app.main as main

    main.DATA_DIR = tmp_dir
    main.DB_PATH = tmp_dir / "state.db"
    main.USERS_DIR = tmp_dir / "users"
    main.ADMIN_TOKEN = "secret-admin-token"
    main.BOOT_USER = "admin"
    main.BOOT_PASSWORD = "test-password-123"

    with TestClient(main.app) as client:
        yield client, main, tmp_dir
    shutil.rmtree(tmp_dir, ignore_errors=True)


@pytest.fixture()
def app_env(_session_app):
    client, main, tmp_dir = _session_app
    import app.automations as automations
    import app.features as features
    import app.oauth as oauth

    # Reset state cleanly between tests while keeping the session-scoped app & admin user intact
    main.INDEX.clear()
    main.locks.clear()
    main.failed_logins.clear()
    features.JOBS.clear()
    oauth._register_hits.clear()
    automations._ICS_CACHE.clear()

    admin = main.get_user_by_name("admin")
    with main.db() as c:
        for tbl in (
            "recordings", "deliveries", "user_settings", "templates", "chats", "chat_messages",
            "processed", "highlights", "integrations", "sent_items", "api_tokens",
            "oauth_clients", "oauth_codes", "oauth_grants", "shares", "people", "voiceprints",
            "archived", "tombstones", "custom_titles", "action_overrides",
            "recording_pins", "recording_notes", "recording_tags",
            "outgoing_webhooks", "calendar_feeds", "fts_chunks", "fts_meta", "chunk_embeddings",
        ):
            c.execute(f"DELETE FROM {tbl}")
        c.execute("DELETE FROM settings WHERE key != 'session_secret'")
        c.execute("DELETE FROM users WHERE id != ?", (admin["id"],))
        c.execute("UPDATE users SET pocket_api_key='', webhook_secret='' WHERE id=?", (admin["id"],))

    for sub in (main.USERS_DIR, tmp_dir / "vault", tmp_dir / "removed-users"):
        if sub.exists():
            shutil.rmtree(sub, ignore_errors=True)
    main.rec_root(admin).mkdir(parents=True, exist_ok=True)

    client.cookies.clear()
    r = client.post("/login", data={"username": "admin", "password": "test-password-123"}, follow_redirects=False)
    assert r.status_code == 303
    assert "error" not in (r.headers.get("location") or "")
    yield client, main, tmp_dir
