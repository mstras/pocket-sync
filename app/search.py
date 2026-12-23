"""SQLite FTS5 full-text search + optional hybrid semantic embeddings (Reciprocal Rank Fusion).

Replaces full-library in-memory BM25 rebuilds with O(1) incremental per-recording indexing in SQLite FTS5.
Used by sidebar search (with highlighted snippets), Ask Pocket, Deep Research, and the MCP connector.
"""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, Request

from .main import INDEX, db, log, require_user
from .render import named_segments

router = APIRouter()
WORD_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9'_-]*")


def init_search_tables():
    with db() as c:
        c.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS fts_chunks USING fts5(
            user_id UNINDEXED,
            rec_id UNINDEXED,
            chunk_idx UNINDEXED,
            start UNINDEXED,
            title,
            speakers,
            tags,
            content,
            tokenize='porter unicode61'
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS fts_meta (
            user_id INTEGER, rec_id TEXT, sig TEXT,
            PRIMARY KEY (user_id, rec_id)
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS chunk_embeddings (
            user_id INTEGER, rec_id TEXT, chunk_idx INTEGER, start REAL,
            model TEXT, emb BLOB,
            PRIMARY KEY (user_id, rec_id, chunk_idx)
        )""")


def _recording_sig(uid: int, rec_id: str, folder: Path, title: str, tags: list[str], note: str) -> str:
    parts = [title, ",".join(sorted(tags)), str(len(note)), str(hash(note))]
    for name in ("recording.json", "speakers.json", "edits.json", "summary.md"):
        p = folder / name
        try:
            st = p.stat()
            parts.append(f"{name}:{st.st_mtime_ns}:{st.st_size}")
        except FileNotFoundError:
            pass
    sdir = folder / "summaries"
    if sdir.is_dir():
        for p in sorted(sdir.glob("*.md")):
            try:
                st = p.stat()
                parts.append(f"{p.name}:{st.st_mtime_ns}:{st.st_size}")
            except FileNotFoundError:
                pass
    return "|".join(parts)


def build_chunks(uid: int, rec_id: str, folder: Path, title: str, date: str, note: str = "") -> list[dict]:
    try:
        rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    segs = named_segments(rec, folder)
    meta = {"rec_id": rec_id, "title": title, "date": date}
    chunks: list[dict] = []
    summ = (folder / "summary.md").read_text(encoding="utf-8") if (folder / "summary.md").exists() else ""
    extra = ""
    if (folder / "summaries").is_dir():
        extra = "\n\n".join(p.read_text(encoding="utf-8") for p in sorted((folder / "summaries").glob("*.md")))
    combined_summary = "\n\n".join(x.strip() for x in (summ, extra, note) if x and x.strip())
    if combined_summary:
        chunks.append({**meta, "start": None, "text": combined_summary[:4000]})
    buf, start, size = [], None, 0
    for s in segs:
        if start is None:
            start = s["start"]
        buf.append(f"{s['speaker']}: {s['text']}")
        size += len(s["text"])
        if size > 1100 or (s["start"] - start) > 120:
            chunks.append({**meta, "start": start, "text": " ".join(buf)})
            buf, start, size = [], None, 0
    if buf:
        chunks.append({**meta, "start": start, "text": " ".join(buf)})
    if not chunks:
        chunks.append({**meta, "start": None, "text": title})
    return chunks


def index_recording(uid: int, rec_id: str, folder: Path, title: str, date: str,
                    speakers: list[str], tags: list[str], note: str = "", force: bool = False):
    """Incrementally index one recording into SQLite FTS5."""
    sig = _recording_sig(uid, rec_id, folder, title, tags, note)
    try:
        with db() as c:
            if not force:
                row = c.execute("SELECT sig FROM fts_meta WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchone()
                if row and row["sig"] == sig:
                    return
            chunks = build_chunks(uid, rec_id, folder, title, date, note)
            c.execute("DELETE FROM fts_chunks WHERE user_id=? AND rec_id=?", (uid, rec_id))
            spk_str = " ".join(speakers)
            tag_str = " ".join(tags)
            for idx, ch in enumerate(chunks):
                c.execute(
                    "INSERT INTO fts_chunks (user_id, rec_id, chunk_idx, start, title, speakers, tags, content) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (uid, rec_id, idx, "" if ch["start"] is None else str(ch["start"]),
                     title, spk_str, tag_str, ch["text"]),
                )
            c.execute(
                "INSERT INTO fts_meta (user_id, rec_id, sig) VALUES (?,?,?) "
                "ON CONFLICT(user_id, rec_id) DO UPDATE SET sig=excluded.sig",
                (uid, rec_id, sig),
            )
    except sqlite3.OperationalError as ex:
        log.debug("fts index skipped for %s: %s", rec_id, ex)


def remove_recording(uid: int, rec_id: str):
    try:
        with db() as c:
            c.execute("DELETE FROM fts_chunks WHERE user_id=? AND rec_id=?", (uid, rec_id))
            c.execute("DELETE FROM fts_meta WHERE user_id=? AND rec_id=?", (uid, rec_id))
            c.execute("DELETE FROM chunk_embeddings WHERE user_id=? AND rec_id=?", (uid, rec_id))
    except sqlite3.OperationalError:
        pass


def remove_user(uid: int):
    try:
        with db() as c:
            c.execute("DELETE FROM fts_chunks WHERE user_id=?", (uid,))
            c.execute("DELETE FROM fts_meta WHERE user_id=?", (uid,))
            c.execute("DELETE FROM chunk_embeddings WHERE user_id=?", (uid,))
    except sqlite3.OperationalError:
        pass


def fts_query(raw: str, require_all: bool = False) -> str:
    """Turn arbitrary user text into a safe FTS5 MATCH query. Preserves quoted phrases."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    tokens: list[str] = []
    for m in re.finditer(r'"([^"]+)"|([a-zA-Z0-9][a-zA-Z0-9\'_-]*)', raw):
        if m.group(1):
            phrase = " ".join(WORD_RE.findall(m.group(1)))
            if phrase:
                tokens.append(f'"{phrase}"')
        elif m.group(2):
            w = m.group(2).replace('"', "")
            if len(w) >= 2:
                # Prefix match on plain words makes typing in sidebar search feel instant
                tokens.append(f'"{w}"*')
    if not tokens:
        return ""
    op = " AND " if require_all else " OR "
    return op.join(tokens[:24])


def search_library(uid: int, query: str) -> dict[str, str]:
    """Sidebar search using FTS5: returns {rec_id: snippet_text} for matching recordings."""
    q = fts_query(query, require_all=True)
    if not q:
        return {}
    out: dict[str, str] = {}
    try:
        with db() as c:
            rows = c.execute(
                """SELECT rec_id,
                          snippet(fts_chunks, 7, '', '', '…', 20) AS snip,
                          bm25(fts_chunks, 0, 0, 0, 0, 4.0, 2.0, 2.0, 1.0) AS rank
                   FROM fts_chunks
                   WHERE fts_chunks MATCH ? AND user_id=?
                   ORDER BY rank
                   LIMIT 300""",
                (q, uid),
            ).fetchall()
        for r in rows:
            if r["rec_id"] not in out:
                out[r["rec_id"]] = (r["snip"] or "").strip()
    except sqlite3.OperationalError as ex:
        log.debug("fts sidebar query failed (%r): %s", q, ex)
    return out


def _semantic_ranks(uid: int, query_vec: list[float], rec_id: str | None = None,
                    allowed_ids: set[str] | None = None) -> dict[tuple[str, int], int]:
    try:
        import numpy as np
    except Exception:
        return {}
    with db() as c:
        if rec_id:
            rows = c.execute(
                "SELECT rec_id, chunk_idx, emb FROM chunk_embeddings WHERE user_id=? AND rec_id=?",
                (uid, rec_id),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT rec_id, chunk_idx, emb FROM chunk_embeddings WHERE user_id=?",
                (uid,),
            ).fetchall()
    if not rows:
        return {}
    qv = np.array(query_vec, dtype="float32")
    qn = float(np.linalg.norm(qv))
    if not qn:
        return {}
    qv = qv / qn
    scored = []
    for r in rows:
        if allowed_ids is not None and r["rec_id"] not in allowed_ids:
            continue
        v = np.frombuffer(r["emb"], dtype="float32")
        if v.shape != qv.shape:
            continue
        scored.append((float(v @ qv), r["rec_id"], int(r["chunk_idx"])))
    scored.sort(key=lambda x: -x[0])
    return {(rid, cidx): rank for rank, (_, rid, cidx) in enumerate(scored[:80], 1)}


def search_chunks(uid: int, query: str, k: int = 12, rec_id: str | None = None,
                  allowed_ids: set[str] | None = None, query_vec: list[float] | None = None) -> list[dict]:
    """Retrieve the best-matching chunks via SQLite FTS5 BM25, optionally fused with semantic embeddings (RRF)."""
    q = fts_query(query, require_all=False)
    fts_rows = []
    if q:
        try:
            with db() as c:
                sql = (
                    "SELECT rec_id, chunk_idx, start, title, content, "
                    "bm25(fts_chunks, 0, 0, 0, 0, 3.0, 1.5, 1.5, 1.0) AS rank "
                    "FROM fts_chunks WHERE fts_chunks MATCH ? AND user_id=?"
                )
                params: list = [q, uid]
                if rec_id:
                    sql += " AND rec_id=?"
                    params.append(rec_id)
                sql += " ORDER BY rank LIMIT ?"
                params.append(max(k * 6, 80))
                fts_rows = c.execute(sql, params).fetchall()
        except sqlite3.OperationalError as ex:
            log.debug("fts search_chunks failed (%r): %s", q, ex)

    # Map (rec_id, chunk_idx) -> chunk dict and RRF score
    chunks_by_key: dict[tuple[str, int], dict] = {}
    scores: dict[tuple[str, int], float] = {}

    for rank, r in enumerate(fts_rows, 1):
        rid = r["rec_id"]
        if allowed_ids is not None and rid not in allowed_ids:
            continue
        cidx = int(r["chunk_idx"])
        key = (rid, cidx)
        e = INDEX.get((uid, rid))
        date = (e.get("recording_at") or "")[:10] if e else ""
        start_val = float(r["start"]) if r["start"] not in ("", None) else None
        chunks_by_key[key] = {
            "rec_id": rid,
            "title": e["title"] if e else r["title"],
            "date": date,
            "start": start_val,
            "text": r["content"],
        }
        scores[key] = scores.get(key, 0.0) + 1.0 / (60.0 + rank)

    if query_vec:
        sem = _semantic_ranks(uid, query_vec, rec_id=rec_id, allowed_ids=allowed_ids)
        missing = [key for key in sem if key not in chunks_by_key]
        if missing:
            with db() as c:
                for rid, cidx in missing:
                    r = c.execute(
                        "SELECT start, title, content FROM fts_chunks WHERE user_id=? AND rec_id=? AND chunk_idx=?",
                        (uid, rid, cidx),
                    ).fetchone()
                    if not r:
                        continue
                    e = INDEX.get((uid, rid))
                    date = (e.get("recording_at") or "")[:10] if e else ""
                    start_val = float(r["start"]) if r["start"] not in ("", None) else None
                    chunks_by_key[(rid, cidx)] = {
                        "rec_id": rid,
                        "title": e["title"] if e else r["title"],
                        "date": date,
                        "start": start_val,
                        "text": r["content"],
                    }
        for key, rank in sem.items():
            if key in chunks_by_key:
                scores[key] = scores.get(key, 0.0) + 1.0 / (60.0 + rank)

    ordered = sorted(scores.items(), key=lambda kv: -kv[1])
    out, per_rec = [], Counter()
    for key, _ in ordered:
        c_dict = chunks_by_key[key]
        if per_rec[c_dict["rec_id"]] >= 4 and not rec_id:
            continue
        per_rec[c_dict["rec_id"]] += 1
        out.append(c_dict)
        if len(out) >= k:
            break
    return out


async def search_chunks_hybrid(uid: int, query: str, k: int = 12, rec_id: str | None = None,
                               allowed_ids: set[str] | None = None) -> list[dict]:
    """Async wrapper that also computes a query embedding when semantic search is enabled."""
    from . import ai
    qvec = None
    if ai.semantic_enabled():
        try:
            with db() as c:
                has_emb = c.execute("SELECT 1 FROM chunk_embeddings WHERE user_id=? LIMIT 1", (uid,)).fetchone()
            if has_emb:
                vecs = await ai.embed_texts([query[:2000]])
                if vecs:
                    qvec = vecs[0]
        except Exception as ex:
            log.debug("semantic query embedding skipped: %s", ex)
    return search_chunks(uid, query, k=k, rec_id=rec_id, allowed_ids=allowed_ids, query_vec=qvec)


async def embed_recording(uid: int, rec_id: str) -> int:
    """Compute and store vector embeddings for one recording's FTS chunks when semantic search is on."""
    from . import ai
    if not ai.semantic_enabled():
        return 0
    try:
        import numpy as np
    except Exception:
        return 0
    with db() as c:
        rows = c.execute(
            "SELECT chunk_idx, start, title, content FROM fts_chunks WHERE user_id=? AND rec_id=? ORDER BY chunk_idx",
            (uid, rec_id),
        ).fetchall()
    if not rows:
        return 0
    texts = [f"{r['title']}\n{r['content']}"[:3000] for r in rows]
    vecs = await ai.embed_texts(texts)
    if not vecs or len(vecs) != len(rows):
        return 0
    model_name = ai.embedding_model_label()
    with db() as c:
        c.execute("DELETE FROM chunk_embeddings WHERE user_id=? AND rec_id=?", (uid, rec_id))
        for r, vec in zip(rows, vecs):
            v = np.array(vec, dtype="float32")
            n = float(np.linalg.norm(v))
            if not n:
                continue
            v = v / n
            start_val = float(r["start"]) if r["start"] not in ("", None) else -1.0
            c.execute(
                "INSERT INTO chunk_embeddings (user_id, rec_id, chunk_idx, start, model, emb) VALUES (?,?,?,?,?,?)",
                (uid, rec_id, int(r["chunk_idx"]), start_val, model_name, v.tobytes()),
            )
    return len(rows)


@router.post("/api/search/reindex")
async def api_search_reindex(request: Request):
    """Rebuild FTS5 index (and semantic embeddings, if enabled) for the signed-in user."""
    u = require_user(request)
    from .features import start_job
    from .meta import get_note

    async def run(job):
        mine = [(rid, e) for (uid, rid), e in list(INDEX.items()) if uid == u["id"]]
        indexed = embedded = 0
        for i, (rid, e) in enumerate(mine, 1):
            job["progress"] = f"Indexing {i} of {len(mine)}…"
            folder = Path(e["_folder"])
            note = get_note(u["id"], rid)
            index_recording(
                u["id"], rid, folder, e["title"], (e.get("recording_at") or "")[:10],
                e.get("speakers") or [], [t["name"] for t in e.get("tags") or [] if t.get("name")],
                note=note, force=True,
            )
            indexed += 1
            try:
                embedded += await embed_recording(u["id"], rid)
            except Exception as ex:
                log.debug("embed skipped for %s: %s", rid, ex)
            await asyncio.sleep(0)
        return {"indexed": indexed, "embedded_chunks": embedded}

    return start_job(u["id"], "reindex", run)
