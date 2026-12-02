-- ============================================================================
-- OSEE Learning Hub — TikTok Live Host LMS (2 Non-Educator Hosts)
-- Menyimpan Product Knowledge CTA, Naskah Verbatim + Panduan Baca,
-- Kalender Sesi Live 2 Jam (Drag & Drop), dan SOP Tata Cara Live.
-- ============================================================================

CREATE TABLE IF NOT EXISTS osee_product_cards (
    id                      SERIAL PRIMARY KEY,
    product_code            VARCHAR(50) UNIQUE NOT NULL,
    product_name            VARCHAR(160) NOT NULL,
    audience_segment        VARCHAR(120) NOT NULL,
    trigger_keywords        JSONB NOT NULL DEFAULT '[]'::jsonb,
    selling_points_json     JSONB NOT NULL DEFAULT '[]'::jsonb,
    cta_script_bio          TEXT NOT NULL,
    cta_script_keranjang    TEXT NOT NULL,
    faq_objections_json     JSONB NOT NULL DEFAULT '[]'::jsonb,
    target_url              TEXT NOT NULL,
    is_active               BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS live_material_packs (
    id                      SERIAL PRIMARY KEY,
    dedup_hash              CHAR(64) UNIQUE NOT NULL,
    category                VARCHAR(40) NOT NULL,   -- 'grammar_myth' | 'rapid_quiz' | 'roleplay' | 'pronunciation' | 'vocab_trend'
    title                   VARCHAR(220) NOT NULL,
    segment_target          VARCHAR(100) NOT NULL,  -- 'Wisuda & CPNS' | 'Kerja & Karir' | 'Beasiswa LN' | 'Daily English'
    duration_min            SMALLINT NOT NULL DEFAULT 20,
    hook_script_verbatim    TEXT NOT NULL,
    teleprompter_script_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    whiteboard_points_json  JSONB NOT NULL DEFAULT '[]'::jsonb,
    quick_quiz_json         JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_name             VARCHAR(150) NOT NULL,
    source_url              TEXT NOT NULL,
    license_code            VARCHAR(60) NOT NULL,
    attribution_text        TEXT NOT NULL,
    usage_count             INT NOT NULL DEFAULT 0,
    last_used_at            TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_live_materials_cat_usage
    ON live_material_packs (category, usage_count ASC, created_at DESC);

CREATE TABLE IF NOT EXISTS live_sessions (
    id                      SERIAL PRIMARY KEY,
    session_date            DATE NOT NULL,
    start_time              VARCHAR(10) NOT NULL DEFAULT '19:00',
    end_time                VARCHAR(10) NOT NULL DEFAULT '21:00',
    host_a_name             VARCHAR(80) NOT NULL DEFAULT 'Host A',
    host_b_name             VARCHAR(80) NOT NULL DEFAULT 'Host B',
    live_title_seo          VARCHAR(220) NOT NULL,
    cta_mode                VARCHAR(30) NOT NULL DEFAULT 'link_bio', -- 'link_bio' | 'keranjang_kuning' | 'both'
    primary_product_code    VARCHAR(50) NOT NULL DEFAULT 'TOEFL_ITP',
    status                  VARCHAR(25) NOT NULL DEFAULT 'scheduled', -- 'scheduled' | 'live_now' | 'completed'
    peak_viewers            INT,
    host_notes              TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS live_session_assignments (
    id                      SERIAL PRIMARY KEY,
    live_session_id         INT NOT NULL REFERENCES live_sessions(id) ON DELETE CASCADE,
    material_pack_id        INT NOT NULL REFERENCES live_material_packs(id) ON DELETE CASCADE,
    segment_slot            VARCHAR(40) NOT NULL DEFAULT 'jam1_materi', -- 'jam1_materi' | 'jam1_quiz' | 'jam2_roleplay' | 'jam2_qna'
    sort_order              INT NOT NULL DEFAULT 1,
    UNIQUE (live_session_id, material_pack_id, segment_slot)
);

CREATE TABLE IF NOT EXISTS host_sop_checklists (
    id                      SERIAL PRIMARY KEY,
    step_order              INT NOT NULL,
    phase                   VARCHAR(25) NOT NULL,   -- 'pre_live' | 'on_air' | 'post_live'
    title                   VARCHAR(160) NOT NULL,
    instruction             TEXT NOT NULL,
    anti_fail_tip           TEXT NOT NULL
);
