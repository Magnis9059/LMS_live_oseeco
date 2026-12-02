"""Repository for TikTok Live Host LMS (PostgreSQL + SQLite parity)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse


LIVE_SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS osee_product_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_code TEXT UNIQUE NOT NULL,
    product_name TEXT NOT NULL,
    audience_segment TEXT NOT NULL,
    trigger_keywords TEXT NOT NULL DEFAULT '[]',
    selling_points_json TEXT NOT NULL DEFAULT '[]',
    cta_script_bio TEXT NOT NULL,
    cta_script_keranjang TEXT NOT NULL,
    faq_objections_json TEXT NOT NULL DEFAULT '[]',
    target_url TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS live_material_packs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dedup_hash TEXT UNIQUE NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    segment_target TEXT NOT NULL,
    duration_min INTEGER NOT NULL DEFAULT 20,
    hook_script_verbatim TEXT NOT NULL,
    teleprompter_script_json TEXT NOT NULL DEFAULT '[]',
    whiteboard_points_json TEXT NOT NULL DEFAULT '[]',
    quick_quiz_json TEXT NOT NULL DEFAULT '[]',
    source_name TEXT NOT NULL,
    source_url TEXT NOT NULL,
    license_code TEXT NOT NULL,
    attribution_text TEXT NOT NULL,
    usage_count INTEGER NOT NULL DEFAULT 0,
    last_used_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS live_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_date TEXT NOT NULL,
    start_time TEXT NOT NULL DEFAULT '19:00',
    end_time TEXT NOT NULL DEFAULT '21:00',
    host_a_name TEXT NOT NULL DEFAULT 'Host A',
    host_b_name TEXT NOT NULL DEFAULT 'Host B',
    live_title_seo TEXT NOT NULL,
    cta_mode TEXT NOT NULL DEFAULT 'link_bio',
    primary_product_code TEXT NOT NULL DEFAULT 'TOEFL_ITP',
    status TEXT NOT NULL DEFAULT 'scheduled',
    peak_viewers INTEGER,
    host_notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS live_session_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    live_session_id INTEGER NOT NULL REFERENCES live_sessions(id) ON DELETE CASCADE,
    material_pack_id INTEGER NOT NULL REFERENCES live_material_packs(id) ON DELETE CASCADE,
    segment_slot TEXT NOT NULL DEFAULT 'jam1_materi',
    sort_order INTEGER NOT NULL DEFAULT 1,
    UNIQUE (live_session_id, material_pack_id, segment_slot)
);

CREATE TABLE IF NOT EXISTS host_sop_checklists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    step_order INTEGER NOT NULL,
    phase TEXT NOT NULL,
    title TEXT NOT NULL,
    instruction TEXT NOT NULL,
    anti_fail_tip TEXT NOT NULL
);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_json_field(val: Any) -> Any:
    if isinstance(val, (list, dict)):
        return val
    if not val:
        return []
    return json.loads(val)


class LiveHostRepository:
    def __init__(self, database_url: str, migrations_dir: Optional[Path] = None) -> None:
        self.database_url = database_url
        self.is_sqlite = database_url.startswith("sqlite:///")
        self.migrations_dir = migrations_dir or (Path(__file__).resolve().parent.parent / "migrations")

        if self.is_sqlite:
            db_path = Path(database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)
            self._sqlite = sqlite3.connect(str(db_path), check_same_thread=False)
            self._sqlite.row_factory = sqlite3.Row
            self._pg = None
        else:
            import psycopg
            parsed = urlparse(database_url)
            if parsed.scheme not in ("postgres", "postgresql"):
                raise ValueError(f"Unsupported DATABASE_URL: {parsed.scheme}")
            self._pg = psycopg.connect(database_url)
            self._sqlite = None

    def close(self) -> None:
        if self._sqlite:
            self._sqlite.close()
        if self._pg:
            self._pg.close()

    def init_schema(self) -> None:
        if self.is_sqlite:
            self._sqlite.executescript(LIVE_SQLITE_SCHEMA)
            self._sqlite.commit()
            return
        sql_path = self.migrations_dir / "001_tiktok_live_host_lms.sql"
        with self._pg.cursor() as cur:
            cur.execute(sql_path.read_text(encoding="utf-8"))
        self._pg.commit()

    def upsert_product_card(self, card: dict) -> None:
        trig = json.dumps(card["trigger_keywords"], ensure_ascii=False)
        pts = json.dumps(card["selling_points"], ensure_ascii=False)
        faq = json.dumps(card["faq_objections"], ensure_ascii=False)

        if self.is_sqlite:
            self._sqlite.execute(
                """
                INSERT INTO osee_product_cards (
                    product_code, product_name, audience_segment, trigger_keywords,
                    selling_points_json, cta_script_bio, cta_script_keranjang,
                    faq_objections_json, target_url, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(product_code) DO UPDATE SET
                    product_name=excluded.product_name,
                    audience_segment=excluded.audience_segment,
                    trigger_keywords=excluded.trigger_keywords,
                    selling_points_json=excluded.selling_points_json,
                    cta_script_bio=excluded.cta_script_bio,
                    cta_script_keranjang=excluded.cta_script_keranjang,
                    faq_objections_json=excluded.faq_objections_json,
                    target_url=excluded.target_url
                """,
                (
                    card["product_code"], card["product_name"], card["audience_segment"],
                    trig, pts, card["cta_script_bio"], card["cta_script_keranjang"],
                    faq, card["target_url"],
                ),
            )
            self._sqlite.commit()
            return

        with self._pg.cursor() as cur:
            cur.execute(
                """
                INSERT INTO osee_product_cards (
                    product_code, product_name, audience_segment, trigger_keywords,
                    selling_points_json, cta_script_bio, cta_script_keranjang,
                    faq_objections_json, target_url
                ) VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s::jsonb, %s)
                ON CONFLICT (product_code) DO UPDATE SET
                    product_name = EXCLUDED.product_name,
                    audience_segment = EXCLUDED.audience_segment,
                    trigger_keywords = EXCLUDED.trigger_keywords,
                    selling_points_json = EXCLUDED.selling_points_json,
                    cta_script_bio = EXCLUDED.cta_script_bio,
                    cta_script_keranjang = EXCLUDED.cta_script_keranjang,
                    faq_objections_json = EXCLUDED.faq_objections_json,
                    target_url = EXCLUDED.target_url
                """,
                (
                    card["product_code"], card["product_name"], card["audience_segment"],
                    trig, pts, card["cta_script_bio"], card["cta_script_keranjang"],
                    faq, card["target_url"],
                ),
            )
        self._pg.commit()

    def replace_sop_checklists(self, items: list[dict]) -> None:
        if self.is_sqlite:
            cnt = self._sqlite.execute("SELECT COUNT(*) FROM host_sop_checklists").fetchone()[0]
            if cnt > 0:
                return
            for item in items:
                self._sqlite.execute(
                    "INSERT INTO host_sop_checklists (step_order, phase, title, instruction, anti_fail_tip) VALUES (?, ?, ?, ?, ?)",
                    (item["step_order"], item["phase"], item["title"], item["instruction"], item["anti_fail_tip"]),
                )
            self._sqlite.commit()
            return

        with self._pg.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM host_sop_checklists")
            if cur.fetchone()[0] > 0:
                return
            for item in items:
                cur.execute(
                    "INSERT INTO host_sop_checklists (step_order, phase, title, instruction, anti_fail_tip) VALUES (%s, %s, %s, %s, %s)",
                    (item["step_order"], item["phase"], item["title"], item["instruction"], item["anti_fail_tip"]),
                )
        self._pg.commit()

    def insert_material_pack(self, pack: dict) -> tuple[int, bool]:
        d_hash = hashlib.sha256(f"{pack['category']}|{pack['title'].strip().lower()}".encode("utf-8")).hexdigest()
        tele_json = json.dumps(pack["teleprompter_script"], ensure_ascii=False)
        wb_json = json.dumps(pack["whiteboard_points"], ensure_ascii=False)
        quiz_json = json.dumps(pack["quick_quiz"], ensure_ascii=False)

        if self.is_sqlite:
            cur = self._sqlite.cursor()
            existing = cur.execute("SELECT id FROM live_material_packs WHERE dedup_hash = ?", (d_hash,)).fetchone()
            if existing:
                return int(existing["id"]), False
            cur.execute(
                """
                INSERT INTO live_material_packs (
                    dedup_hash, category, title, segment_target, duration_min,
                    hook_script_verbatim, teleprompter_script_json, whiteboard_points_json,
                    quick_quiz_json, source_name, source_url, license_code, attribution_text,
                    usage_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    d_hash, pack["category"], pack["title"], pack["segment_target"],
                    pack.get("duration_min", 20), pack["hook_script_verbatim"],
                    tele_json, wb_json, quiz_json,
                    pack["source_name"], pack["source_url"], pack["license_code"],
                    pack["attribution_text"], _now_iso(),
                ),
            )
            self._sqlite.commit()
            return int(cur.lastrowid), True

        with self._pg.cursor() as cur:
            cur.execute(
                """
                INSERT INTO live_material_packs (
                    dedup_hash, category, title, segment_target, duration_min,
                    hook_script_verbatim, teleprompter_script_json, whiteboard_points_json,
                    quick_quiz_json, source_name, source_url, license_code, attribution_text
                ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s, %s)
                ON CONFLICT (dedup_hash) DO NOTHING
                RETURNING id
                """,
                (
                    d_hash, pack["category"], pack["title"], pack["segment_target"],
                    pack.get("duration_min", 20), pack["hook_script_verbatim"],
                    tele_json, wb_json, quiz_json,
                    pack["source_name"], pack["source_url"], pack["license_code"],
                    pack["attribution_text"],
                ),
            )
            row = cur.fetchone()
            if not row:
                cur.execute("SELECT id FROM live_material_packs WHERE dedup_hash = %s", (d_hash,))
                ex = cur.fetchone()
                self._pg.commit()
                return int(ex[0]), False
            pack_id = int(row[0])
        self._pg.commit()
        return pack_id, True

    def list_product_cards(self) -> list[dict]:
        sql = "SELECT * FROM osee_product_cards WHERE is_active = TRUE ORDER BY id"
        if self.is_sqlite:
            rows = self._sqlite.execute(sql.replace("TRUE", "1")).fetchall()
            out = [dict(r) for r in rows]
        else:
            with self._pg.cursor() as cur:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                out = [dict(zip(cols, r)) for r in cur.fetchall()]
        for r in out:
            r["trigger_keywords"] = _parse_json_field(r.get("trigger_keywords"))
            r["selling_points"] = _parse_json_field(r.pop("selling_points_json", "[]"))
            r["faq_objections"] = _parse_json_field(r.pop("faq_objections_json", "[]"))
        return out

    def list_sop_checklists(self) -> list[dict]:
        sql = "SELECT * FROM host_sop_checklists ORDER BY step_order ASC"
        if self.is_sqlite:
            return [dict(r) for r in self._sqlite.execute(sql).fetchall()]
        with self._pg.cursor() as cur:
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def list_material_packs(self, category: Optional[str] = None) -> list[dict]:
        base = "SELECT * FROM live_material_packs "
        order = "ORDER BY usage_count ASC, id DESC"
        if self.is_sqlite:
            if category and category != "all":
                rows = self._sqlite.execute(base + "WHERE category = ? " + order, (category,)).fetchall()
            else:
                rows = self._sqlite.execute(base + order).fetchall()
            out = [dict(r) for r in rows]
        else:
            with self._pg.cursor() as cur:
                if category and category != "all":
                    cur.execute(base + "WHERE category = %s " + order, (category,))
                else:
                    cur.execute(base + order)
                cols = [d[0] for d in cur.description]
                out = [dict(zip(cols, r)) for r in cur.fetchall()]
        for r in out:
            r["teleprompter_script"] = _parse_json_field(r.pop("teleprompter_script_json", "[]"))
            r["whiteboard_points"] = _parse_json_field(r.pop("whiteboard_points_json", "[]"))
            r["quick_quiz"] = _parse_json_field(r.pop("quick_quiz_json", "[]"))
        return out

    def create_session(self, payload: dict) -> int:
        if self.is_sqlite:
            cur = self._sqlite.cursor()
            cur.execute(
                """
                INSERT INTO live_sessions (
                    session_date, start_time, end_time, host_a_name, host_b_name,
                    live_title_seo, cta_mode, primary_product_code, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?)
                """,
                (
                    payload["session_date"], payload.get("start_time", "19:00"),
                    payload.get("end_time", "21:00"), payload.get("host_a_name", "Host A"),
                    payload.get("host_b_name", "Host B"), payload["live_title_seo"],
                    payload.get("cta_mode", "link_bio"), payload.get("primary_product_code", "TOEFL_ITP"),
                    _now_iso(),
                ),
            )
            self._sqlite.commit()
            return int(cur.lastrowid)

        with self._pg.cursor() as cur:
            cur.execute(
                """
                INSERT INTO live_sessions (
                    session_date, start_time, end_time, host_a_name, host_b_name,
                    live_title_seo, cta_mode, primary_product_code, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'scheduled')
                RETURNING id
                """,
                (
                    payload["session_date"], payload.get("start_time", "19:00"),
                    payload.get("end_time", "21:00"), payload.get("host_a_name", "Host A"),
                    payload.get("host_b_name", "Host B"), payload["live_title_seo"],
                    payload.get("cta_mode", "link_bio"), payload.get("primary_product_code", "TOEFL_ITP"),
                ),
            )
            sid = int(cur.fetchone()[0])
        self._pg.commit()
        return sid

    def assign_material_to_session(self, session_id: int, material_pack_id: int, segment_slot: str) -> None:
        if self.is_sqlite:
            self._sqlite.execute(
                """
                INSERT OR IGNORE INTO live_session_assignments (live_session_id, material_pack_id, segment_slot, sort_order)
                VALUES (?, ?, ?, 1)
                """,
                (session_id, material_pack_id, segment_slot),
            )
            self._sqlite.execute(
                "UPDATE live_material_packs SET usage_count = usage_count + 1, last_used_at = ? WHERE id = ?",
                (_now_iso(), material_pack_id),
            )
            self._sqlite.commit()
            return

        with self._pg.cursor() as cur:
            cur.execute(
                """
                INSERT INTO live_session_assignments (live_session_id, material_pack_id, segment_slot, sort_order)
                VALUES (%s, %s, %s, 1)
                ON CONFLICT (live_session_id, material_pack_id, segment_slot) DO NOTHING
                """,
                (session_id, material_pack_id, segment_slot),
            )
            cur.execute(
                "UPDATE live_material_packs SET usage_count = usage_count + 1, last_used_at = NOW() WHERE id = %s",
                (material_pack_id,),
            )
        self._pg.commit()

    def remove_assignment(self, assignment_id: int) -> None:
        if self.is_sqlite:
            self._sqlite.execute("DELETE FROM live_session_assignments WHERE id = ?", (assignment_id,))
            self._sqlite.commit()
            return
        with self._pg.cursor() as cur:
            cur.execute("DELETE FROM live_session_assignments WHERE id = %s", (assignment_id,))
        self._pg.commit()

    def update_session_status(
        self,
        session_id: int,
        status: Optional[str] = None,
        cta_mode: Optional[str] = None,
        peak_viewers: Optional[int] = None,
        host_notes: Optional[str] = None,
    ) -> None:
        fields = []
        values: list[Any] = []
        if status is not None:
            fields.append("status = ?" if self.is_sqlite else "status = %s")
            values.append(status)
        if cta_mode is not None:
            fields.append("cta_mode = ?" if self.is_sqlite else "cta_mode = %s")
            values.append(cta_mode)
        if peak_viewers is not None:
            fields.append("peak_viewers = ?" if self.is_sqlite else "peak_viewers = %s")
            values.append(peak_viewers)
        if host_notes is not None:
            fields.append("host_notes = ?" if self.is_sqlite else "host_notes = %s")
            values.append(host_notes)
        if not fields:
            return

        values.append(session_id)
        sql = f"UPDATE live_sessions SET {', '.join(fields)} WHERE id = " + ("?" if self.is_sqlite else "%s")
        if self.is_sqlite:
            self._sqlite.execute(sql, tuple(values))
            self._sqlite.commit()
            return
        with self._pg.cursor() as cur:
            cur.execute(sql, tuple(values))
        self._pg.commit()

    def list_sessions_with_assignments(self) -> list[dict]:
        sess_sql = "SELECT * FROM live_sessions ORDER BY session_date ASC, start_time ASC, id ASC"
        assign_sql = """
            SELECT lsa.id AS assignment_id, lsa.live_session_id, lsa.segment_slot, lsa.sort_order,
                   lmp.*
            FROM live_session_assignments lsa
            JOIN live_material_packs lmp ON lmp.id = lsa.material_pack_id
            ORDER BY lsa.segment_slot, lsa.id
        """
        if self.is_sqlite:
            sessions = [dict(r) for r in self._sqlite.execute(sess_sql).fetchall()]
            assigns = [dict(r) for r in self._sqlite.execute(assign_sql).fetchall()]
        else:
            with self._pg.cursor() as cur:
                cur.execute(sess_sql)
                scols = [d[0] for d in cur.description]
                sessions = [dict(zip(scols, r)) for r in cur.fetchall()]
                cur.execute(assign_sql)
                acols = [d[0] for d in cur.description]
                assigns = [dict(zip(acols, r)) for r in cur.fetchall()]

        by_sess: dict[int, list[dict]] = {}
        for a in assigns:
            a["teleprompter_script"] = _parse_json_field(a.pop("teleprompter_script_json", "[]"))
            a["whiteboard_points"] = _parse_json_field(a.pop("whiteboard_points_json", "[]"))
            a["quick_quiz"] = _parse_json_field(a.pop("quick_quiz_json", "[]"))
            by_sess.setdefault(int(a["live_session_id"]), []).append(a)

        for s in sessions:
            if isinstance(s.get("session_date"), date):
                s["session_date"] = s["session_date"].isoformat()
            s["assignments"] = by_sess.get(int(s["id"]), [])
        return sessions
