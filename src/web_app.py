"""Lightweight mobile-first FastAPI web app for TikTok Live Host LMS & Admin Planner."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from src.config import Settings
from src.live_cron import run_live_cron_seed_and_fetch
from src.live_repo import LiveHostRepository


TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def get_settings() -> Settings:
    return Settings.from_env()


def get_repo(settings: Optional[Settings] = None) -> LiveHostRepository:
    cfg = settings or get_settings()
    repo = LiveHostRepository(cfg.database_url)
    repo.init_schema()
    return repo


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    # Seed default products, SOPs & starter verbatim scripts cleanly on startup
    run_live_cron_seed_and_fetch(cfg, offline_only=True)
    yield


app = FastAPI(
    title="OSEE TikTok Live Host LMS",
    description="Mobile-first Teleprompter LMS & Drag-Drop Live Scheduler for osee.co.id",
    lifespan=lifespan,
)


class CreateSessionRequest(BaseModel):
    session_date: str
    start_time: str = "19:00"
    end_time: str = "21:00"
    host_a_name: str = "Host A"
    host_b_name: str = "Host B"
    live_title_seo: str
    cta_mode: Literal["link_bio", "keranjang_kuning", "both"] = "link_bio"
    primary_product_code: str = "TOEFL_ITP"


class AssignMaterialRequest(BaseModel):
    live_session_id: int
    material_pack_id: int
    segment_slot: Literal["jam1_materi", "jam1_quiz", "jam2_roleplay", "jam2_qna"] = "jam1_materi"


class UpdateSessionRequest(BaseModel):
    status: Optional[Literal["scheduled", "live_now", "completed"]] = None
    cta_mode: Optional[Literal["link_bio", "keranjang_kuning", "both"]] = None
    peak_viewers: Optional[int] = None
    host_notes: Optional[str] = None


class RunCronRequest(BaseModel):
    offline_only: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
@app.get("/host", response_class=HTMLResponse)
def host_dashboard(request: Request, session_id: Optional[int] = None):
    repo = get_repo()
    try:
        sessions = repo.list_sessions_with_assignments()
        products = repo.list_product_cards()
        sops = repo.list_sop_checklists()

        active_session = None
        if sessions:
            if session_id is not None:
                active_session = next((s for s in sessions if int(s["id"]) == session_id), sessions[0])
            else:
                active_session = next((s for s in sessions if s["status"] != "completed"), sessions[0])

        return templates.TemplateResponse(
            request=request,
            name="host.html",
            context={
                "page": "host",
                "sessions": sessions,
                "active_session": active_session,
                "products": products,
                "sops": sops,
            },
        )
    finally:
        repo.close()


@app.get("/admin", response_class=HTMLResponse)
def admin_planner(request: Request, category: str = "all"):
    repo = get_repo()
    try:
        sessions = repo.list_sessions_with_assignments()
        materials = repo.list_material_packs(category=category)
        products = repo.list_product_cards()
        return templates.TemplateResponse(
            request=request,
            name="admin.html",
            context={
                "page": "admin",
                "sessions": sessions,
                "materials": materials,
                "products": products,
                "selected_category": category,
            },
        )
    finally:
        repo.close()


@app.get("/api/sessions")
def api_list_sessions():
    repo = get_repo()
    try:
        return {"sessions": repo.list_sessions_with_assignments()}
    finally:
        repo.close()


@app.post("/api/sessions", status_code=201)
def api_create_session(payload: CreateSessionRequest):
    repo = get_repo()
    try:
        sid = repo.create_session(payload.model_dump())
        return {"id": sid, "status": "created"}
    finally:
        repo.close()


@app.patch("/api/sessions/{session_id}")
def api_update_session(session_id: int, payload: UpdateSessionRequest):
    repo = get_repo()
    try:
        repo.update_session_status(
            session_id=session_id,
            status=payload.status,
            cta_mode=payload.cta_mode,
            peak_viewers=payload.peak_viewers,
            host_notes=payload.host_notes,
        )
        return {"id": session_id, "status": "updated"}
    finally:
        repo.close()


@app.get("/api/materials")
def api_list_materials(category: str = "all"):
    repo = get_repo()
    try:
        return {"materials": repo.list_material_packs(category=category)}
    finally:
        repo.close()


@app.post("/api/assignments", status_code=201)
def api_assign_material(payload: AssignMaterialRequest):
    repo = get_repo()
    try:
        repo.assign_material_to_session(
            session_id=payload.live_session_id,
            material_pack_id=payload.material_pack_id,
            segment_slot=payload.segment_slot,
        )
        return {"status": "assigned"}
    finally:
        repo.close()


@app.delete("/api/assignments/{assignment_id}")
def api_delete_assignment(assignment_id: int):
    repo = get_repo()
    try:
        repo.remove_assignment(assignment_id)
        return {"status": "deleted"}
    finally:
        repo.close()


@app.get("/api/products")
def api_list_products():
    repo = get_repo()
    try:
        return {"products": repo.list_product_cards()}
    finally:
        repo.close()


@app.post("/api/cron/run-live")
def api_run_live_cron(payload: RunCronRequest = RunCronRequest()):
    try:
        result = run_live_cron_seed_and_fetch(get_settings(), offline_only=payload.offline_only)
        return JSONResponse(content=result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
