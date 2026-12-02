# OSEE TikTok Live Host LMS (Mobile-First)

Dashboard LMS ringan khusus **2 Host TikTok Live non-edukator** untuk akun **`osee.co.id`**, dilengkapi:
- **Mode Host (`/host` & `/`)**: Teleprompter verbatim kata-per-kata (`Host A` & `Host B`), panduan pelafalan Bahasa Indonesia (`Cara Baca: ...`), tabel whiteboard `Salah vs Benar`, kuis cepat kolom komentar, skrip CTA **Link di Bio** & **Keranjang Kuning**, dan checklist SOP Live.
- **Admin Planner (`/admin`)**: Kalender jadwal sesi 2 jam dengan **Drag & Drop** (desktop) / 1-tap assign (HP) serta tombol trigger cron materi variatif.

## Quick Start
```bash
pip install -r requirements.txt
cp .env.example .env
uvicorn src.web_app:app --host 0.0.0.0 --port 8090
```
Buka di HP/Browser: `http://localhost:8090/host` | Admin Planner: `http://localhost:8090/admin`
