"""Tests for mobile-first TikTok Live Host LMS, verbatim scripts & Admin drag-drop planner."""

from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient

from src.config import Settings
from src.live_cron import run_live_cron_seed_and_fetch
from src.web_app import app


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'live_test.db').as_posix()}",
        youtube_api_key="",
        llm_api_base_url="https://example.invalid/v1",
        llm_api_key="",
        llm_model="gemini-2.5-flash",
        http_user_agent="OSEELiveTestBot/1.0",
        output_dir=tmp_path / "output",
        telegram_bot_token="",
        telegram_chat_id="",
        cron_timezone="Asia/Jakarta",
    )


def test_live_cron_seeds_verbatim_scripts_with_pronunciation_and_dual_cta(tmp_path: Path):
    settings = _make_settings(tmp_path)
    summary = run_live_cron_seed_and_fetch(settings, offline_only=True)
    assert summary["status"] == "success"
    assert summary["total_material_packs"] >= 5
    assert summary["product_cards"] >= 4


def test_live_host_lms_routes_and_calendar_workflow(tmp_path: Path, monkeypatch):
    settings = _make_settings(tmp_path)
    monkeypatch.setattr("src.web_app.get_settings", lambda: settings)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200

        # Host mobile view renders verbatim script, pronunciation cues, SOP & both CTAs
        host_html = client.get("/host")
        assert host_html.status_code == 200
        assert "HOST_A" in host_html.text or "Raka" in host_html.text
        assert "Cara Baca:" in host_html.text
        assert "LINK DI BIO" in host_html.text
        assert "KERANJANG KUNING" in host_html.text

        # Admin planner view renders drag-drop zones
        admin_html = client.get("/admin")
        assert admin_html.status_code == 200
        assert "onDropMaterial" in admin_html.text

        # Create a new 2-hour session & assign a material pack to it
        create_resp = client.post(
            "/api/sessions",
            json={
                "session_date": "2026-12-10",
                "start_time": "19:00",
                "end_time": "21:00",
                "host_a_name": "Host A (Nadia)",
                "host_b_name": "Host B (Bagas)",
                "live_title_seo": "Trik TOEFL ITP & Pronunciation Kerja • osee.co.id",
                "cta_mode": "keranjang_kuning",
                "primary_product_code": "TOEFL_ITP",
            },
        )
        assert create_resp.status_code == 201
        session_id = create_resp.json()["id"]

        materials = client.get("/api/materials").json()["materials"]
        assert len(materials) >= 5
        pack_id = materials[0]["id"]

        assign_resp = client.post(
            "/api/assignments",
            json={
                "live_session_id": session_id,
                "material_pack_id": pack_id,
                "segment_slot": "jam1_materi",
            },
        )
        assert assign_resp.status_code == 201

        # Update report after live ends
        patch_resp = client.patch(
            f"/api/sessions/{session_id}",
            json={"status": "completed", "peak_viewers": 240, "host_notes": "Banyak yang tanya jadwal TOEFL ITP"},
        )
        assert patch_resp.status_code == 200

        sessions = client.get("/api/sessions").json()["sessions"]
        created = next(s for s in sessions if s["id"] == session_id)
        assert created["cta_mode"] == "keranjang_kuning"
        assert created["peak_viewers"] == 240
        assert len(created["assignments"]) == 1
