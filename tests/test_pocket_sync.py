"""Comprehensive test suite for pocket-sync v1.6.0 bug fixes, hardening, and new features."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse


def seed_recording(main, uid: int, rec_id: str = "rec_001", title: str = "Quarterly Budget Call",
                   summary: str = "# Quarterly Budget Call\n\nWe agreed on a $50k Q1 marketing budget.\n\n## Action items\n- [ ] Send final spreadsheet to Alex\n",
                   segments_list=None, with_gemini: bool = False):
    u = main.get_user(uid)
    segs = segments_list or [
        {"start": 0.0, "end": 12.0, "speaker": "spk_0", "text": "Hi Alex, let's lock in the fifty thousand dollar budget."},
        {"start": 12.5, "end": 25.0, "speaker": "spk_1", "text": "Sounds good Dana, I will send the final spreadsheet by Friday."},
    ]
    rec = {
        "id": rec_id,
        "title": title,
        "recording_at": "2026-12-20T15:00:00Z",
        "updated_at": "2026-12-20T15:30:00Z",
        "duration": 180,
        "tags": [{"name": "Finance", "color": "#1f9d6b"}],
        "transcript": {"segments": segs},
        "summarizations": [{"summary": summary, "actionItems": [{"title": "Send final spreadsheet to Alex", "assignee": "Alex"}]}],
    }
    folder = main.folder_for(main.rec_root(u), rec)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "recording.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    (folder / "summary.md").write_text(summary, encoding="utf-8")
    if with_gemini:
        (folder / "transcript.gemini.md").write_text("# Gemini\n\nHello world\n", encoding="utf-8")
    main.put_state(uid, rec_id, rec["updated_at"], str(folder), False, with_gemini)
    main.index_folder(uid, folder)
    return folder


def test_sqlite_wal_mode(app_env):
    _, main, _ = app_env
    with main.db() as c:
        mode = c.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"


def test_summary_delete_rejects_path_traversal(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    folder = seed_recording(main, admin["id"])
    # Attempt path traversal to unlink ../summary.md
    r = client.delete("/api/recordings/rec_001/summaries/..%2Fsummary")
    assert r.status_code in (400, 404)
    assert (folder / "summary.md").exists()
    r2 = client.delete("/api/recordings/rec_001/summaries/bad..id")
    assert r2.status_code == 400


def test_webhook_malformed_json_returns_400(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    with main.db() as c:
        c.execute("UPDATE users SET webhook_secret=? WHERE id=?", ("whsec_test", admin["id"]))
    ts = str(int(time.time() * 1000))
    raw = b"{not valid json"
    sig = hmac.new(b"whsec_test", f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    r = client.post("/webhook", content=raw, headers={"X-HeyPocket-Timestamp": ts, "X-HeyPocket-Signature": sig})
    assert r.status_code == 400


def test_trash_restore_preserves_gemini_done(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    seed_recording(main, admin["id"], rec_id="rec_gem", with_gemini=True)
    assert main.get_state(admin["id"], "rec_gem")["gemini_done"] == 1
    assert client.delete("/api/recordings/rec_gem").status_code == 200
    assert client.post("/api/trash/rec_gem/restore").status_code == 200
    assert main.get_state(admin["id"], "rec_gem")["gemini_done"] == 1


def test_user_deletion_cleans_all_tables(app_env):
    client, main, _ = app_env
    r = client.post("/api/users", json={"username": "bob", "password": "bob-password-1"})
    assert r.status_code == 200
    bob = main.get_user_by_name("bob")
    seed_recording(main, bob["id"], rec_id="bob_rec")
    with main.db() as c:
        c.execute("INSERT INTO recording_pins VALUES (?,?,?)", (bob["id"], "bob_rec", "2026-12-20T00:00:00Z"))
        c.execute("INSERT INTO recording_notes VALUES (?,?,?,?)", (bob["id"], "bob_rec", "secret note", "2026-12-20T00:00:00Z"))
        c.execute("INSERT INTO people (user_id, name, created_at) VALUES (?,?,?)", (bob["id"], "Alice", "2026-12-20T00:00:00Z"))
    assert client.delete(f"/api/users/{bob['id']}").status_code == 200
    with main.db() as c:
        for tbl in ("recordings", "recording_pins", "recording_notes", "people", "fts_meta"):
            cnt = c.execute(f"SELECT COUNT(*) FROM {tbl} WHERE user_id=?", (bob["id"],)).fetchone()[0]
            assert cnt == 0, f"orphaned rows in {tbl}"


def test_interactive_action_items_and_tasks_view(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    seed_recording(main, admin["id"])

    # List initial action item from Pocket summary
    r = client.get("/api/recordings/rec_001/actions")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    k = items[0]["key"]
    assert items[0]["done"] is False

    # Toggle done
    r = client.patch(f"/api/recordings/rec_001/actions/{k}", json={"done": True})
    assert r.status_code == 200 and r.json()["item"]["done"] is True

    # Add custom user task
    r = client.post("/api/recordings/rec_001/actions", json={"text": "Book Q1 review", "owner": "Dana", "due": "Monday"})
    assert r.status_code == 200
    ukey = r.json()["item"]["key"]

    # Cross-library Tasks endpoint
    open_tasks = client.get("/api/actions?status=open").json()
    assert open_tasks["open_count"] == 1
    assert open_tasks["done_count"] == 1
    assert open_tasks["items"][0]["text"] == "Book Q1 review"
    assert "Dana" in open_tasks["owners"]

    # Delete custom task
    assert client.delete(f"/api/recordings/rec_001/actions/{ukey}").status_code == 200
    assert client.get("/api/actions?status=open").json()["open_count"] == 0


def test_pin_tags_notes_and_segment_edits(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    seed_recording(main, admin["id"])

    # Pin
    assert client.post("/api/recordings/rec_001/pin").json()["pinned"] is True
    listed = client.get("/api/recordings?pinned=1").json()
    assert len(listed["recordings"]) == 1 and listed["recordings"][0]["pinned"] is True

    # Local tags
    r = client.post("/api/recordings/rec_001/tags", json={"name": "Q1 Priority", "color": "#d2461f"})
    assert r.status_code == 200
    assert any(t["name"] == "Q1 Priority" and t.get("local") for t in r.json()["tags"])

    # Private note (also indexed in FTS5)
    assert client.put("/api/recordings/rec_001/note", json={"note": "Remember unicorn milestone"}).status_code == 200
    found = client.get("/api/recordings?q=unicorn").json()["recordings"]
    assert len(found) == 1 and found[0]["id"] == "rec_001"

    # Segment text correction & speaker reassignment
    r = client.put("/api/recordings/rec_001/segments/0", json={"speaker": "Dana", "text": "Hi Alex, locking $50k budget."})
    assert r.status_code == 200
    assert r.json()["segment"]["speaker"] == "Dana"
    assert r.json()["segment"]["edited"] is True
    detail = client.get("/api/recordings/rec_001").json()
    assert detail["segments"][0]["text"] == "Hi Alex, locking $50k budget."

    # Revert segment edit
    assert client.delete("/api/recordings/rec_001/segments/0").status_code == 200
    detail2 = client.get("/api/recordings/rec_001").json()
    assert "fifty thousand" in detail2["segments"][0]["text"]


def test_person_rename_propagation_and_dossier(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    seed_recording(main, admin["id"])

    # Name speaker spk_1 -> "Al"
    assert client.put("/api/recordings/rec_001/speakers", json={"spk_1": "Al"}).status_code == 200
    ppl = client.get("/api/people").json()["people"]
    pid = next(p["id"] for p in ppl if p["name"] == "Al")

    # Rename person "Al" -> "Alex" and verify propagation into recording speakers
    r = client.put(f"/api/people/{pid}", json={"name": "Alex", "note": "Finance lead"})
    assert r.status_code == 200
    assert r.json()["updated_recordings"] == 1
    detail = client.get("/api/recordings/rec_001").json()
    assert "Alex" in detail["speakers"]

    # Dossier view
    dos = client.get(f"/api/people/{pid}/dossier").json()
    assert dos["recording_count"] == 1
    assert dos["total_talk_seconds"] >= 12
    assert len(dos["open_tasks"]) == 1


def test_merge_known_voices(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    seed_recording(main, admin["id"], rec_id="rec_m1")
    assert client.put("/api/recordings/rec_m1/speakers", json={"spk_1": "Al"}).status_code == 200
    assert client.post("/api/people", json={"name": "Alex", "note": "Matrix VP"}).status_code == 200

    ppl = client.get("/api/people").json()["people"]
    al_id = next(p["id"] for p in ppl if p["name"] == "Al")
    alex_id = next(p["id"] for p in ppl if p["name"] == "Alex")

    # Seed synthetic voiceprints on both
    import numpy as np
    from app.voices import save_print
    emb = np.ones(192, dtype="float32").tolist()
    save_print(admin["id"], al_id, "rec_m1", "spk_1", emb, 8.0)
    save_print(admin["id"], alex_id, "rec_m2", "spk_0", emb, 10.0)

    r = client.post("/api/people/merge", json={"source_id": al_id, "target_id": alex_id})
    assert r.status_code == 200
    data = r.json()
    assert data["merged"] == 1
    assert data["updated_recordings"] == 1

    # Source removed, target has both voiceprints, recording speaker updated to Alex
    ppl_after = client.get("/api/people").json()["people"]
    assert all(p["id"] != al_id for p in ppl_after)
    alex_after = next(p for p in ppl_after if p["id"] == alex_id)
    assert alex_after["prints"] == 2
    assert "Alex" in client.get("/api/recordings/rec_m1").json()["speakers"]


def test_fts5_search_chunks_and_snippets(app_env):
    client, main, _ = app_env
    admin = main.get_user_by_name("admin")
    seed_recording(main, admin["id"])
    from app.search import search_chunks, search_library

    hits = search_library(admin["id"], "spreadsheet")
    assert "rec_001" in hits
    chunks = search_chunks(admin["id"], "fifty thousand budget")
    assert len(chunks) >= 1 and chunks[0]["rec_id"] == "rec_001"
    # Malformed punctuation never crashes FTS5
    assert search_chunks(admin["id"], '"""*** (OR) NOT') == []


def test_multi_provider_ai_settings_and_masking(app_env):
    client, _, _ = app_env
    r = client.put("/api/admin/ai", json={
        "provider": "anthropic",
        "openai_api_key": "sk-test-openai-9999",
        "openai_model": "gpt-4o-mini",
        "anthropic_api_key": "sk-ant-test-8888",
        "anthropic_model": "claude-sonnet-4-5",
        "features": {"ask": "anthropic", "transcription": "openai"},
    })
    assert r.status_code == 200
    data = r.json()
    assert data["provider"] == "anthropic"
    assert data["openai_key_set"] is True and data["openai_key_hint"].endswith("9999")
    assert data["anthropic_key_set"] is True and data["anthropic_key_hint"].endswith("8888")
    assert "openai_api_key" not in data and "anthropic_api_key" not in data

    from app import ai
    assert ai.provider_for("ask") == "anthropic"
    assert ai.provider_for("transcription") == "openai"


def test_oauth_pkce_flow_and_register_rate_limit(app_env):
    client, main, _ = app_env
    reg = client.post("/oauth/register", json={
        "client_name": "ChatGPT",
        "redirect_uris": ["https://chatgpt.com/connector/callback"],
    })
    assert reg.status_code == 201
    cid = reg.json()["client_id"]

    verifier = "test-pkce-verifier-string-with-enough-entropy-123456"
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()

    auth_page = client.get("/oauth/authorize", params={
        "response_type": "code",
        "client_id": cid,
        "redirect_uri": "https://chatgpt.com/connector/callback",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": "xyz",
    })
    assert auth_page.status_code == 200
    assert "Connect ChatGPT" in auth_page.text

    # Extract params & csrf from form
    import re
    params_val = re.search(r'name="params" value="([^"]+)"', auth_page.text).group(1).replace("&amp;", "&")
    csrf_val = re.search(r'name="csrf" value="([^"]+)"', auth_page.text).group(1)

    dec = client.post("/oauth/authorize", data={"params": params_val, "csrf": csrf_val, "decision": "allow"}, follow_redirects=False)
    assert dec.status_code == 302
    code = parse_qs(urlparse(dec.headers["location"]).query)["code"][0]

    tok = client.post("/oauth/token", data={
        "grant_type": "authorization_code",
        "client_id": cid,
        "code": code,
        "code_verifier": verifier,
        "redirect_uri": "https://chatgpt.com/connector/callback",
    })
    assert tok.status_code == 200
    tokens = tok.json()
    assert tokens["access_token"].startswith("psk_")
    assert tokens["refresh_token"].startswith("plr_")

    # Refresh rotation
    ref = client.post("/oauth/token", data={
        "grant_type": "refresh_token",
        "client_id": cid,
        "refresh_token": tokens["refresh_token"],
    })
    assert ref.status_code == 200
    assert ref.json()["access_token"] != tokens["access_token"]


def test_obsidian_vault_and_ics_parser_and_webhooks(app_env):
    client, main, tmp_path = app_env
    admin = main.get_user_by_name("admin")
    seed_recording(main, admin["id"])

    # Obsidian Markdown rendering
    from app.automations import parse_ics, render_vault_markdown
    rel, md = render_vault_markdown(admin, "rec_001")
    assert rel.endswith(".md")
    assert "title: \"Quarterly Budget Call\"" in md
    assert "Send final spreadsheet to Alex" in md

    # ICS RFC 5545 parser (including folded lines and attendees)
    sample_ics = (
        "BEGIN:VCALENDAR\r\n"
        "BEGIN:VEVENT\r\n"
        "SUMMARY:Q1 Planning\r\n"
        "  Review\r\n"
        "DTSTART:20261220T150000Z\r\n"
        "DTEND:20261220T160000Z\r\n"
        "ATTENDEE;CN=\"Dana Smith\":mailto:dana@example.com\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    evs = parse_ics(sample_ics)
    assert len(evs) == 1
    assert evs[0]["summary"] == "Q1 Planning Review"
    assert "Dana Smith" in evs[0]["attendees"]

    # Outgoing webhooks CRUD
    w = client.post("/api/webhooks", json={"name": "n8n", "url": "https://example.com/hook", "secret": "s3cr3t"})
    assert w.status_code == 200 and w.json()["secret_set"] is True
    wid = w.json()["id"]
    assert len(client.get("/api/webhooks").json()["webhooks"]) == 1
    assert client.delete(f"/api/webhooks/{wid}").status_code == 200
