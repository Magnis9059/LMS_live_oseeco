"""Cron engine & verbatim script synthesizer for non-educator TikTok Live hosts."""

from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta
from typing import Optional
import requests

from src.adapters.voa_rss_adapter import VOARSSAdapter
from src.adapters.wikipedia_adapter import SimpleWikipediaAdapter
from src.config import Settings
from src.live_repo import LiveHostRepository
from src.models import CurriculumNode

logger = logging.getLogger("osee.live_cron")


OSEE_PRODUCT_CARDS_SEED = [
    {
        "product_code": "TOEFL_ITP",
        "product_name": "TOEFL ITP® Digital Resmi (ETS Authorized Test Center)",
        "audience_segment": "Mahasiswa Wisuda, CPNS, BUMN, Beasiswa Dalam Negeri (LPDP)",
        "trigger_keywords": ["wisuda", "skripsi", "cpns", "bumn", "lpdp dalam negeri", "skor toefl", "resmi"],
        "selling_points": [
            "Resmi dari ETS melalui OSEE sebagai Authorized Test Center (bermitra dengan IIEF & ITC).",
            "Bisa dikerjakan secara Digital / Online Remote Proctoring tanpa harus datang ke luar kota.",
            "Tersedia pilihan jadwal tes harian dan Practice Test (Mockup) sebelum ambil tes resmi.",
        ],
        "cta_script_bio": (
            "Buat kakak yang tadi nanya syarat wisuda, CPNS, atau BUMN: di OSEE ada tes TOEFL ITP® Digital resmi ETS "
            "yang bisa dikerjakan online! Cek jadwal terdekat dan daftar langsung lewat LINK DI BIO (osee.co.id) sekarang ya!"
        ),
        "cta_script_keranjang": (
            "Buat yang butuh TOEFL ITP® resmi buat wisuda atau BUMN, langsung klik KERANJANG KUNING nomor 1 sekarang — "
            "ada simulasi dan jadwal tes resminya di OSEE!"
        ),
        "faq_objections": [
            {"q": "Sertifikatnya resmi dan diakui kampus/BUMN gak?", "a": "Resmi kak! OSEE itu Authorized Test Center ETS Indonesia, jadi sertifikatnya resmi standar ETS untuk syarat wisuda, CPNS, BUMN, dan beasiswa dalam negeri."},
            {"q": "Kalau skor belum pede gimana?", "a": "Ambil Practice Test (Mockup) dulu kak di osee.co.id biar ketahuan skor awalnya sebelum daftar tes resmi."},
        ],
        "target_url": "https://osee.co.id/",
    },
    {
        "product_code": "TOEFL_IBT",
        "product_name": "TOEFL iBT® Home Edition & Persiapan Beasiswa Luar Negeri",
        "audience_segment": "Target Kuliah Luar Negeri, IISMA, LPDP Luar Negeri, IUP PTN",
        "trigger_keywords": ["luar negeri", "beasiswa", "iisma", "ibt", "speaking writing", "s2"],
        "selling_points": [
            "Mengukur lengkap 4 skill: Reading, Listening, Speaking, dan Writing standar internasional.",
            "Tersedia opsi simulasi (Practice Test) iBT serta jalur pendaftaran resmi Home Edition.",
            "Cocok untuk pendaftaran universitas luar negeri, IUP PTN, IISMA, dan LPDP Luar Negeri.",
        ],
        "cta_script_bio": (
            "Yang punya mimpi kuliah ke luar negeri atau daftar beasiswa LPDP/IISMA, kamu wajib kenalan sama TOEFL iBT®! "
            "Di osee.co.id ada simulasi iBT dan kelas persiapannya — klik LINK DI BIO buat cek detailnya ya!"
        ),
        "cta_script_keranjang": (
            "Mau ngejar beasiswa luar negeri? Langsung tap KERANJANG KUNING untuk paket persiapan & simulasi TOEFL iBT® resmi dari OSEE!"
        ),
        "faq_objections": [
            {"q": "Apa bedanya TOEFL ITP sama TOEFL iBT?", "a": "Singkatnya: TOEFL ITP itu untuk kebutuhan dalam negeri (wisuda/BUMN/LPDP DN), tanpa tes Speaking. Kalau TOEFL iBT menguji 4 skill termasuk Speaking & Writing, dipakai buat kuliah & beasiswa luar negeri."},
        ],
        "target_url": "https://osee.co.id/",
    },
    {
        "product_code": "TOEIC",
        "product_name": "TOEIC® Listening & Reading + Persiapan Bahasa Inggris Kerja",
        "audience_segment": "Lulusan SMK, Mahasiswa Vokasi, Fresh Graduate, Karyawan BUMN & MNC",
        "trigger_keywords": ["kerja", "interview", "cv", "lamar", "smk", "hotel", "kantor", "toeic"],
        "selling_points": [
            "Sertifikasi resmi berstandar internasional khusus konteks dunia kerja, perkantoran, perhotelan, dan industri.",
            "Banyak disyaratkan oleh perusahaan multinasional, maskapai, perhotelan bintang 4–5, dan BUMN.",
            "Di OSEE tersedia simulasi TOEIC® + jadwal tes resminya secara praktis.",
        ],
        "cta_script_bio": (
            "Buat pejuang kerja, anak SMK, atau fresh graduate yang lagi siapin CV dan interview: banyak kantor & BUMN cari skor TOEIC®! "
            "Cek paket simulasi dan tes resmi TOEIC® lewat LINK DI BIO (osee.co.id)!"
        ),
        "cta_script_keranjang": (
            "Lagi siapin lamaran kerja? Cek KERANJANG KUNING nomor 2 buat simulasi dan pendaftaran tes TOEIC® resmi di OSEE!"
        ),
        "faq_objections": [
            {"q": "Untuk lamar kerja mending TOEFL atau TOEIC?", "a": "Kalau fokusnya melamar perusahaan swasta/multinasional/perhotelan, TOEIC sangat relevan karena materinya seputar dunia kerja. Cek info lengkapnya di link bio osee.co.id ya kak!"},
        ],
        "target_url": "https://osee.co.id/",
    },
    {
        "product_code": "PREP_COURSE",
        "product_name": "Kursus Persiapan Tes, General English & AI Tutor (osee.co.id)",
        "audience_segment": "Pemula yang masih takut ngomong Inggris, pelajar SMP-SMA, pekerja sibuk",
        "trigger_keywords": ["pemula", "dari nol", "takut salah", "kursus", "les", "ai tutor", "latihan"],
        "selling_points": [
            "Ada kelas General English, English Discoveries, sampai Preparation Course (TOEFL/TOEIC) bersama pengajar profesional.",
            "Dilengkapi fasilitas belajar mandiri termasuk AI Tutor dan portal Learning Hub untuk latihan kapan saja.",
            "Cocok untuk yang merasa Bahasa Inggris-nya masih dari nol sebelum ikut tes sertifikasi.",
        ],
        "cta_script_bio": (
            "Merasa Bahasa Inggris masih dari nol dan sering minder? Tenang, di osee.co.id nggak cuma tes kok, ada kelas General English, "
            "Preparation Course, sama AI Tutor buat latihan mandiri! Klik LINK DI BIO buat konsultasi kelas yang pas!"
        ),
        "cta_script_keranjang": (
            "Buat yang pengen dibimbing dari nol biar nggak bingung lagi, langsung cek KERANJANG KUNING untuk program kursus & AI Tutor dari OSEE!"
        ),
        "faq_objections": [
            {"q": "Kalau bahasa Inggris aku masih nol banget bisa ikut?", "a": "Bisa banget kak! Mulai dari kelas General English atau latihan mandiri pakai AI Tutor di osee.co.id dulu, nanti pelan-pelan naik ke Preparation Course."},
        ],
        "target_url": "https://osee.co.id/",
    },
]


HOST_SOP_SEED = [
    {
        "step_order": 1,
        "phase": "pre_live",
        "title": "Audio Mic Clip-On & Lighting Jernih",
        "instruction": "Pasang mic clip-on di kedua host, uji rekam 5 detik untuk memastikan suara Bahasa Inggris terdengar jernih tanpa gema.",
        "anti_fail_tip": "Penonton edukasi langsung swipe jika pelafalan terdengar mendem/pecah.",
    },
    {
        "step_order": 2,
        "phase": "pre_live",
        "title": "Siapkan Whiteboard / Green Screen Kata",
        "instruction": "Pastikan papan tulis kecil atau overlay teks terlihat di layar untuk menulis kata 'Salah vs Benar' dan opsi kuis A/B/C/D.",
        "anti_fail_tip": "Jangan cuma ngobrol tanpa visual — visual menjaga retensi penonton baru.",
    },
    {
        "step_order": 3,
        "phase": "pre_live",
        "title": "Judul Live Mengandung Keyword Pencarian + Pin Komentar",
        "instruction": "Isi judul spesifik (contoh: 'Bongkar Jebakan TOEFL & Grammar Kerja • osee.co.id') lalu pin komentar berisi ajakan klik Link Bio / cek etalase.",
        "anti_fail_tip": "Hindari judul umum seperti 'Ngobrol Santai' atau 'Live Malam'.",
    },
    {
        "step_order": 4,
        "phase": "on_air",
        "title": "Zero-Minute Hook (Jangan Tunggu Ramai!)",
        "instruction": "Begitu tombol Go Live ditekan, langsung baca Naskah Hook 15 detik pertama di Tab Rundown dalam tempo energik.",
        "anti_fail_tip": "Kalimat 'Kita tunggu penonton lain masuk dulu ya' membuat 80% penonton pertama langsung kabur.",
    },
    {
        "step_order": 5,
        "phase": "on_air",
        "title": "Baca Panduan Pelafalan [Cara Baca] dengan Santai",
        "instruction": "Kedua host tidak perlu minder jika bukan guru: cukup baca persis kolom [Baca: ...] dan dialog Host A / Host B di teleprompter.",
        "anti_fail_tip": "Kalau Host B pura-pura salah ucap lalu Host A membetulkan sesuai naskah, interaksi komentar langsung naik.",
    },
    {
        "step_order": 6,
        "phase": "on_air",
        "title": "Pattern Interrupt & Reset Konteks Tiap 15 Menit",
        "instruction": "Setiap 10–15 menit ubah aktivitas (tulis papan -> lempar Poll -> baca komen -> Roleplay) dan bacakan ulang ringkasan untuk penonton yang baru masuk.",
        "anti_fail_tip": "Jangan menyebut kata terlarang atau spam link URL berulang-ulang di komentar.",
    },
    {
        "step_order": 7,
        "phase": "post_live",
        "title": "Catat Peak Viewers & Top Pertanyaan Penonton",
        "instruction": "Setelah Live selesai, isi form ringkasan di Tab SOP agar admin tahu topik mana yang paling ramai komentarnya.",
        "anti_fail_tip": "Topik yang paling banyak ditanyakan otomatis diprioritaskan di jadwal minggu depan.",
    },
]


# Paket naskah siap baca khusus host non-edukator (lengkap dengan panduan pelafalan Bahasa Indonesia)
BUILTIN_VERBATIM_LIVE_PACKS = [
    {
        "category": "grammar_myth",
        "title": "Stop Bilang 'I Very Like' & 'Thank You Before'! (5 Kesalahan Paling Sering)",
        "segment_target": "Daily English",
        "duration_min": 25,
        "hook_script_verbatim": (
            "HOST A: Stop bilang 'I very like' atau 'Thank you before' kalau nggak mau bikin bule bingung! "
            "HOST B: Loh emang salah ya kak? Aku sering banget pake itu di email! "
            "HOST A: Hari ini di Live osee.co.id kita bongkar 5 kalimat Inggris orang Indonesia yang ternyata salah kaprah — "
            "ketik angka 1 di komen kalau kalian pernah pakai salah satunya!"
        ),
        "teleprompter_script": [
            {"speaker": "HOST_B", "cue": "[Semangat, tunjuk kamera]", "text": "Halo semuanya yang baru join! Sebelum kita mulai, ketik 1 di komen kalau kalian sering mikir pakai bahasa Indonesia dulu baru di-Inggrisin kata per kata!"},
            {"speaker": "HOST_A", "cue": "[Tulis di papan: I very like ❌]", "text": "Nah jebakan pertama: 'I very like coffee' — ini salah ya guys. Kata 'like' itu kata kerja, nggak bisa langsung ditempel 'very'. Yang benar pakai 'really': 'I REALLY like coffee'.", "pronunciation_guide": "I really like coffee [baca: ai RI-li laik KO-fi]"},
            {"speaker": "HOST_B", "cue": "[Ekspresi kaget]", "text": "Waduh, pantesan! Terus yang sering banget dipakai anak kuliahan sama kantor nih kak: 'Thank you before!' Pas tutup chat WA ke dosen atau klien bule."},
            {"speaker": "HOST_A", "cue": "[Tulis di papan: Thank you before ❌ -> Thank you in advance ✅]", "text": "Di bahasa Inggris nggak ada istilah 'thank you before' ya! Yang bener dan sopan banget buat email kerja atau dosen adalah: 'Thank you in advance'. Artinya makasih sebelumnya.", "pronunciation_guide": "Thank you in advance [baca: thengk yu in ed-VENS]"},
            {"speaker": "HOST_B", "cue": "[Baca 2-3 nama komentator]", "text": "Halo Kak [Nama Komentar] yang baru masuk! Buat yang lagi nyiapin bahasa Inggris buat kerja atau tes TOEFL/TOEIC, nanti habis kuis kita spill cara cek skor resminya di osee.co.id ya!"},
        ],
        "whiteboard_points": [
            {"wrong": "I very like it", "right": "I really like it", "read_as": "ai RI-li laik it", "meaning": "Aku sangat menyukainya"},
            {"wrong": "Thank you before", "right": "Thank you in advance", "read_as": "thengk yu in ed-VENS", "meaning": "Terima kasih sebelumnya"},
            {"wrong": "I am boring", "right": "I am bored", "read_as": "ai em BORD", "meaning": "Aku bosan (bukan 'membosankan')"},
            {"wrong": "Discuss about", "right": "Discuss (tanpa about)", "read_as": "dis-KAS", "meaning": "Membahas tentang"},
        ],
        "quick_quiz": [
            {
                "question": "Kalimat penutup email resmi yang benar adalah: '___ for your help.'",
                "options": {"A": "Thank you before", "B": "Thank you in advance", "C": "Thanks beforely", "D": "Thanking before"},
                "answer": "B",
                "read_as": "thengk yu in ed-VENS",
                "host_explanation": "Jawabannya B ya guys! 'Thank you before' itu terjemahan langsung Indonesia. Standar profesionalnya adalah 'Thank you in advance'.",
            },
            {
                "question": "Kalau kamu lagi ngerasa bosan saat nunggu antrean, bilangnya:",
                "options": {"A": "I am boring", "B": "I am bore", "C": "I am bored", "D": "I very bore"},
                "answer": "C",
                "read_as": "ai em BORD",
                "host_explanation": "Jawabannya C: 'I am bored'. Kalau kamu bilang 'I am boring', artinya kamu bilang dirimu orang yang membosankan!",
            },
            {
                "question": "Pilih kalimat yang benar saat menyukai musik:",
                "options": {"A": "I very like music", "B": "I really like music", "C": "I much like music", "D": "I very liking music"},
                "answer": "B",
                "read_as": "ai RI-li laik MYU-zik",
                "host_explanation": "Jawabannya B ya! Kata kerja 'like' dipasangkan dengan 'really', bukan 'very'.",
            },
        ],
        "source_name": "OSEE Live Curriculum Editorial + Wikibooks Common Errors (CC BY-SA 4.0)",
        "source_url": "https://en.wikibooks.org/wiki/English_in_Use",
        "license_code": "CC_BY_SA_4.0",
        "attribution_text": "Disusun dari referensi tata bahasa terbuka Wikibooks (CC BY-SA 4.0) dan tim OSEE.",
    },
    {
        "category": "rapid_quiz",
        "title": "3 Jebakan TOEFL ITP Structure Paling Sering Bikin Skor Mentok di 450!",
        "segment_target": "Wisuda & CPNS",
        "duration_min": 25,
        "hook_script_verbatim": (
            "HOST A: Mahasiswa semester akhir atau pejuang BUMN wajib merapat! "
            "HOST B: Kenapa tuh kak? Skor TOEFL-nya suka nyangkut di 450 ya? "
            "HOST A: Betul! Hari ini kita bedah 3 trik soal TOEFL ITP yang sering banget ngejebak walau keliatannya gampang. "
            "Ketik `MAU` di komen biar kita langsung mulai soal nomor 1!"
        ),
        "teleprompter_script": [
            {"speaker": "HOST_A", "cue": "[Tunjukkan papan / green screen soal]", "text": "Ingat rumus rahasia Structure TOEFL ITP bagian awal: cukup cari 1 Subject dan 1 Verb utama dulu! Jangan ketipu sama koma-koma di tengah kalimat."},
            {"speaker": "HOST_B", "cue": "[Acting bingung]", "text": "Bentar kak, berarti kalau di kalimat udah ada kata kerja 'is' atau 'was', nggak boleh nambah kata kerja lagi ya?"},
            {"speaker": "HOST_A", "cue": "[Antusias]", "text": "Tepat banget! Dalam satu kalimat tunggal nggak boleh ada dua verb utama tanpa kata hubung. Yuk langsung tes ke penonton di komen!"},
            {"speaker": "HOST_B", "cue": "[Arahkan ke CTA jika ada yang tanya wisuda]", "text": "Nah buat kakak-kakak yang lagi butuh sertifikat TOEFL ITP resmi buat wisuda atau BUMN, osee.co.id itu Authorized Test Center ETS resmi — cek Link di Bio buat pilih jadwal tes online-nya ya!"},
        ],
        "whiteboard_points": [
            {"wrong": "The manager, along with his staff, ARE...", "right": "The manager, along with his staff, IS...", "read_as": "dhe ME-ni-jer ... iz", "meaning": "Subjek tetap 'The manager' (tunggal), abaikan frasa di antara dua koma!"},
            {"wrong": "Despite of the rain", "right": "Despite the rain / In spite of the rain", "read_as": "dis-PAIT dhe rein", "meaning": "'Despite' TIDAK pernah pakai 'of'!"},
        ],
        "quick_quiz": [
            {
                "question": "The new regulation, together with two supporting policies, ___ announced yesterday.",
                "options": {"A": "were", "B": "was", "C": "are", "D": "have been"},
                "answer": "B",
                "read_as": "dhe nyu re-gyu-LEI-syen ... woz e-NAUNST",
                "host_explanation": "Jawabannya B ('was')! Triknya: abaikan kalimat di antara dua koma ('together with...'). Subjek utamanya tunggal ('The new regulation') dan ada 'yesterday' (masa lampau), jadi pakai 'was'.",
            },
            {
                "question": "___ the heavy traffic, Sarah arrived at the ETS test center on time.",
                "options": {"A": "Despite of", "B": "Although", "C": "Despite", "D": "Because"},
                "answer": "C",
                "read_as": "dis-PAIT dhe HE-vi TRE-fik",
                "host_explanation": "Jawabannya C ('Despite')! Setelah titik-titik itu frasa benda ('the heavy traffic', bukan kalimat lengkap) dan arti kalimatnya bertentangan. Ingat: 'Despite' tidak pernah pakai 'of'!",
            },
            {
                "question": "Not only ___ the essay, but she also practiced TOEFL speaking.",
                "options": {"A": "she wrote", "B": "did she write", "C": "she write", "D": "writing she"},
                "answer": "B",
                "read_as": "not ON-li did syi rait",
                "host_explanation": "Jawabannya B ('did she write')! Kalau kalimat diawali kata negatif seperti 'Not only', posisinya dibalik kayak kalimat tanya (Inversi): kata bantu 'did' maju sebelum 'she'.",
            },
        ],
        "source_name": "Kurikulum Merdeka Fase F + OSEE TOEFL Prep Framework",
        "source_url": "https://osee.co.id/",
        "license_code": "OSEE_ORIGINAL_EDU",
        "attribution_text": "Soal orisinal tim kurikulum OSEE Learning Hub untuk latihan Structure TOEFL ITP.",
    },
    {
        "category": "roleplay",
        "title": "Roleplay 2 Host: Interview Kerja Bahasa Inggris ('Tell Me About Yourself')",
        "segment_target": "Kerja & Karir",
        "duration_min": 30,
        "hook_script_verbatim": (
            "HOST B: Besok ada panggilan interview kerja tapi HRD-nya bakal nanya pakai bahasa Inggris? "
            "HOST A: Jangan panik dan jangan jawab kepanjangan! Di segmen ini kita roleplay langsung cara jawab 'Tell me about yourself' "
            "yang rapi dalam 30 detik. Tonton sampai habis biar nggak nge-blank!"
        ),
        "teleprompter_script": [
            {"speaker": "HOST_A", "cue": "[Berperan jadi HRD, duduk tegak]", "text": "Good evening! Thank you for joining today. First question: Can you tell me a little bit about yourself?", "pronunciation_guide": "Ken yu tel mi e LI-tel bit e-BAUT yor-SELF?"},
            {"speaker": "HOST_B", "cue": "[Versi SALAH dulu biar lucu]", "text": "Uh... my name is Budi, I live in Bekasi, my hobby is playing game, I am the second child of three siblings... Eh salah ya kak kalau jawab gitu ke HRD?"},
            {"speaker": "HOST_A", "cue": "[Ketawa ramah, arahkan ke rumus]", "text": "Hahaha iyaa! HRD nggak nanya silsilah keluarga atau hobi main game. Pakai rumus 3 langkah: Present (Sekarang siapa) - Past (Pengalaman apa) - Future (Kenapa lamar di sini). Coba baca versi benarnya!"},
            {"speaker": "HOST_B", "cue": "[Versi BENAR, percaya diri]", "text": "Sure! Currently, I am a fresh graduate in Management with internship experience in digital marketing. Previously, I handled social media campaigns that grew engagement by 30%. Now, I am excited to bring those skills to your company.", "pronunciation_guide": "KA-rent-li, ai em e fres GRE-ju-et... PRI-vi-es-li, ai HEN-deld..."},
            {"speaker": "HOST_A", "cue": "[Apresiasi + bridge ke TOEIC]", "text": "Keren banget! Nah buat kalian yang mau melamar ke perusahaan multinasional atau perhotelan dan butuh bukti skor bahasa Inggris kerja, langsung cek simulasi dan tes TOEIC® resmi di osee.co.id via Link di Bio!"},
        ],
        "whiteboard_points": [
            {"wrong": "My hobby is sleeping / I am 2nd child", "right": "Present - Past - Future Formula", "read_as": "PRE-zent - Past - FYU-cer", "meaning": "Status sekarang -> Pengalaman -> Alasan melamar"},
            {"wrong": "I graduated in 2025, I am jobless", "right": "I am a fresh graduate with experience in...", "read_as": "ai em e fres GRE-ju-et", "meaning": "Fokus ke skill & pengalaman magang/proyek"},
        ],
        "quick_quiz": [
            {
                "question": "Saat ditanya kelebihan diri ('What is your strength?'), kalimat paling profesional adalah:",
                "options": {"A": "I am very diligent and never sleep.", "B": "I am detail-oriented and able to work under tight deadlines.", "C": "I don't know, ask my friend.", "D": "I like salary very much."},
                "answer": "B",
                "read_as": "ai em DI-teil O-ri-en-tid",
                "host_explanation": "Jawabannya B ya! 'Detail-oriented' (teliti) dan 'tight deadlines' (tenggat waktu ketat) itu kosakata favorit HRD di interview maupun soal TOEIC.",
            },
            {
                "question": "Kata bahasa Inggris untuk 'pengalaman magang' di CV/interview adalah:",
                "options": {"A": "Internship", "B": "Internal", "C": "Scholar", "D": "Homework"},
                "answer": "A",
                "read_as": "IN-tern-syip",
                "host_explanation": "Jawabannya A: 'Internship'! Jangan ketukar sama 'Scholarship' (beasiswa) ya guys.",
            },
        ],
        "source_name": "OSEE SMK & Career English + Business English Pod Context",
        "source_url": "https://www.businessenglishpod.com/",
        "license_code": "PROPRIETARY_LINK_ONLY",
        "attribution_text": "Skrip roleplay orisinal OSEE yang terinspirasi topik komunikasi kerja & Business English Pod.",
    },
    {
        "category": "pronunciation",
        "title": "Jangan Sampai Salah Baca! 6 Kata Bahasa Inggris yang Bikin Malu Kalau Keliru",
        "segment_target": "Daily English",
        "duration_min": 20,
        "hook_script_verbatim": (
            "HOST A: Kalian baca kata 'S-A-L-M-O-N' itu 'sal-mon' atau 'se-men'? "
            "HOST B: Eh bukannya 'sal-mon' ya kak? Di restoran aku bilangnya salmon! "
            "HOST A: Hati-hati huruf 'L'-nya silent! Yuk cek 6 kata sehari-hari yang cara bacanya sering ketuker — komen kata mana yang baru kalian tau!"
        ),
        "teleprompter_script": [
            {"speaker": "HOST_A", "cue": "[Tulis besar di papan: SALMON]", "text": "Nomor satu: S-A-L-M-O-N. Huruf L-nya hilang (silent L), jadi dibacanya 'SE-men' atau 'SA-men' ya guys, bukan 'sal-mon'.", "pronunciation_guide": "Salmon [baca: SE-men / SA-men]"},
            {"speaker": "HOST_B", "cue": "[Tunjuk papan: RECEIPT]", "text": "Nomor dua nih yang sering di kasir kafe: R-E-C-E-I-P-T (struk belanja). Ini bacanya 're-sip' atau 'ri-SIT' sih kak? Huruf P-nya dibaca nggak?"},
            {"speaker": "HOST_A", "cue": "[Coret huruf P di papan]", "text": "Huruf P-nya juga silent! Jadi bacanya 'ri-SIT', bukan 'ri-SIPT'. Coba ulang bareng penonton: ri-SIT!", "pronunciation_guide": "Receipt [baca: ri-SIT]"},
            {"speaker": "HOST_B", "cue": "[Pancing komentar]", "text": "Komen jujur di bawah, dari 6 kata di papan tadi, kalian bener berapa? Yang mau latihan pelafalan sama AI Tutor setiap hari, bisa cek Link di Bio osee.co.id ya!"},
        ],
        "whiteboard_points": [
            {"wrong": "Sal-mon (L dibaca)", "right": "Salmon -> SE-men (L hilang)", "read_as": "SE-men", "meaning": "Ikan salmon"},
            {"wrong": "Ri-sipt (P dibaca)", "right": "Receipt -> ri-SIT (P hilang)", "read_as": "ri-SIT", "meaning": "Struk / tanda terima"},
            {"wrong": "We-dnes-dei", "right": "Wednesday -> WENZ-dei", "read_as": "WENZ-dei", "meaning": "Hari Rabu"},
            {"wrong": "Is-lend", "right": "Island -> AI-lend (S hilang)", "read_as": "AI-lend", "meaning": "Pulau"},
        ],
        "quick_quiz": [
            {
                "question": "Cara baca yang benar untuk kata 'RECEIPT' (struk belanja) adalah:",
                "options": {"A": "ri-SIPT", "B": "ri-SIT", "C": "re-KAI-pt", "D": "ri-SEIP"},
                "answer": "B",
                "read_as": "ri-SIT",
                "host_explanation": "Jawabannya B ('ri-SIT')! Huruf P di kata 'receipt' itu silent letter atau tidak diucapkan.",
            },
            {
                "question": "Dalam kata 'ISLAND' (pulau), huruf mana yang TIDAK dibaca?",
                "options": {"A": "Huruf I", "B": "Huruf L", "C": "Huruf S", "D": "Huruf D"},
                "answer": "C",
                "read_as": "AI-lend",
                "host_explanation": "Jawabannya C: huruf S! Jadi bacanya 'AI-lend', bukan 'is-lend'.",
            },
        ],
        "source_name": "Oxford Learner's Pronunciation Guide + OSEE Live Editorial",
        "source_url": "https://www.oxfordlearnersdictionaries.com/",
        "license_code": "PROPRIETARY_LINK_ONLY",
        "attribution_text": "Referensi pelafalan standar internasional, naskah dialog disusun orisinal oleh tim OSEE.",
    },
    {
        "category": "vocab_trend",
        "title": "Beasiswa & TOEFL iBT: 4 Kosakata Keren Pengganti 'Very Good / Very Important'",
        "segment_target": "Beasiswa LN",
        "duration_min": 20,
        "hook_script_verbatim": (
            "HOST A: Mau nulis motivation letter LPDP atau esai TOEFL iBT tapi kata-katanya masih 'very good' sama 'very important'? "
            "HOST B: Waduh, aku banget tuh! Emang efeknya ke skor Writing apa kak? "
            "HOST A: Nilai kosakata bakal dianggap level dasar! Yuk ganti pakai 4 kata akademik ini biar tulisan dan speaking kamu langsung naik kelas!"
        ),
        "teleprompter_script": [
            {"speaker": "HOST_A", "cue": "[Tulis: Very important ❌ -> Crucial ✅]", "text": "Daripada nulis 'Education is very important', ganti pakai 'Crucial' atau 'Essential'. Bunyinya langsung akademik banget!", "pronunciation_guide": "Crucial [baca: KRU-syel]"},
            {"speaker": "HOST_B", "cue": "[Tulis: Very big ❌ -> Massive / Significant ✅]", "text": "Kalau 'masalahnya sangat besar' di esai TOEFL iBT atau IELTS, berarti jangan 'very big problem', tapi 'a significant issue' ya kak?"},
            {"speaker": "HOST_A", "cue": "[Setuju + CTA Beasiswa]", "text": "Betul banget! Buat teman-teman yang lagi incar beasiswa LPDP luar negeri atau IISMA, di osee.co.id ada simulasi TOEFL iBT® dan kelas persiapannya — cek Link di Bio ya!"},
        ],
        "whiteboard_points": [
            {"wrong": "Very important", "right": "Crucial / Essential", "read_as": "KRU-syel / i-SEN-syel", "meaning": "Sangat penting"},
            {"wrong": "Very big", "right": "Significant / Massive", "read_as": "sig-NI-fi-kent", "meaning": "Besar / signifikan"},
            {"wrong": "Very good", "right": "Exceptional / Remarkable", "read_as": "ik-SEP-syen-el", "meaning": "Luar biasa"},
        ],
        "quick_quiz": [
            {
                "question": "Sinonim akademik yang paling tepat menggantikan 'very important' dalam esai beasiswa adalah:",
                "options": {"A": "Crucial", "B": "Tiny", "C": "Casual", "D": "Fragile"},
                "answer": "A",
                "read_as": "KRU-syel",
                "host_explanation": "Jawabannya A ('Crucial')! Artinya sangat penting atau krusial.",
            },
            {
                "question": "Kata 'Significant' paling pas menggantikan frasa:",
                "options": {"A": "Very small", "B": "Very big / meaningful", "C": "Very sleepy", "D": "Very loud"},
                "answer": "B",
                "read_as": "sig-NI-fi-kent",
                "host_explanation": "Jawabannya B! 'Significant' berarti besar atau cukup berpengaruh dalam data dan argumen akademik.",
            },
        ],
        "source_name": "EAP Foundation Academic Word List + OSEE Editorial",
        "source_url": "https://www.eapfoundation.com/vocab/academic/awllists/",
        "license_code": "PROPRIETARY_LINK_ONLY",
        "attribution_text": "Adaptasi kosakata Academic Word List (AWL) menjadi naskah live orisinal OSEE.",
    },
]


def _extract_sentences_for_live(body_markdown: str) -> list[str]:
    clean = body_markdown.split("\n---", 1)[0]
    lines = [ln.strip() for ln in clean.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    sents = re.split(r"(?<=[.!?])\s+", " ".join(lines))
    return [s.strip() for s in sents if 40 <= len(s.strip()) <= 180]


def _synthesize_live_pack_from_open_text(
    title: str,
    summary: str,
    body_markdown: str,
    source_name: str,
    source_url: str,
    license_code: str,
    attribution_text: str,
    settings: Settings,
) -> Optional[dict]:
    """Turn open-licensed article/news into a verbatim 2-host non-educator Live Pack."""
    if settings.llm_api_key:
        try:
            prompt = (
                f"Ubah bacaan open-licensed berikut menjadi 1 paket NASKAH LIVE TIKTOK 2 HOST NON-EDUKATOR (Bahasa Indonesia santai + contoh English).\n"
                f"Judul Sumber: {title}\nIsi: {body_markdown[:1500]}\n"
                "Kembalikan HANYA JSON object dengan key: "
                "title, segment_target ('Daily English'|'Wisuda & CPNS'|'Kerja & Karir'|'Beasiswa LN'), "
                "hook_script_verbatim, teleprompter_script (array of {speaker:'HOST_A'|'HOST_B', cue, text, pronunciation_guide}), "
                "whiteboard_points (array of {wrong, right, read_as, meaning}), "
                "quick_quiz (array of {question, options:{A,B,C,D}, answer, read_as, host_explanation})."
            )
            resp = requests.post(
                f"{settings.llm_api_base_url}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key}", "Content-Type": "application/json"},
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": "Kamu penulis naskah TikTok Live edukasi bahasa Inggris untuk host non-guru. Output valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.6,
                },
                timeout=30,
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"].strip()
            cleaned = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
            parsed = json.loads(cleaned)
            parsed.update({
                "category": "vocab_trend",
                "duration_min": 20,
                "source_name": source_name,
                "source_url": source_url,
                "license_code": license_code,
                "attribution_text": attribution_text,
            })
            return parsed
        except Exception as exc:
            logger.warning("LLM live script synth fallback (%s): %s", title, exc)

    sentences = _extract_sentences_for_live(body_markdown)
    if not sentences:
        return None

    sample_sentence = sentences[0]
    words = re.findall(r"\b[a-zA-Z]{5,11}\b", sample_sentence)
    if not words:
        return None
    vocab = words[len(words) // 2].lower()
    blanked = re.sub(rf"\b{re.escape(vocab)}\b", "______", sample_sentence, count=1)

    return {
        "category": "vocab_trend",
        "title": f"Bedah Bacaan & Kosakata Populer: {title.replace('Reading Text: ', '')}",
        "segment_target": "Beasiswa LN",
        "duration_min": 20,
        "hook_script_verbatim": (
            f"HOST A: Yuk latihan baca artikel bahasa Inggris bareng tanpa bikin ngantuk! "
            f"HOST B: Topiknya tentang '{title.replace('Reading Text: ', '')}' ya kak? "
            f"HOST A: Betul! Kita ambil 1 kalimat asli dan tes tebak kata kuncinya buat latihan Reading TOEFL/IELTS!"
        ),
        "teleprompter_script": [
            {"speaker": "HOST_B", "cue": "[Tampilkan teks di layar]", "text": f"Nah teman-teman coba lihat kalimat di layar ini: \"{sample_sentence}\" — kira-kira apa maksudnya?"},
            {"speaker": "HOST_A", "cue": "[Sorot kosakata kunci]", "text": f"Fokus ke kata '{vocab}'. Dalam bacaan TOEFL atau IELTS Reading, kita nggak perlu ngerti semua kata — cukup tangkap kata kuncinya aja!", "pronunciation_guide": f"Kata kunci: {vocab} (ucapkan jelas)"},
            {"speaker": "HOST_B", "cue": "[Ajak komentar + CTA]", "text": "Buat yang mau latihan baca artikel bertingkat A1 sampai C1 secara gratis atau tes skor resmi, langsung klik Link di Bio osee.co.id ya!"},
        ],
        "whiteboard_points": [
            {"wrong": "Baca & artikan semua kata satu per satu", "right": f"Skimming kata kunci (fokus: '{vocab}')", "read_as": vocab, "meaning": "Tangkap ide utama paragraf lebih cepat"},
        ],
        "quick_quiz": [
            {
                "question": f'Lengkapi kalimat dari bacaan ini: "{blanked}"',
                "options": {"A": vocab, "B": "transportation", "C": "calculator", "D": "refrigerator"},
                "answer": "A",
                "read_as": vocab,
                "host_explanation": f"Jawabannya A ('{vocab}') sesuai kalimat asli dari artikel '{title}'.",
            }
        ],
        "source_name": source_name,
        "source_url": source_url,
        "license_code": license_code,
        "attribution_text": attribution_text,
    }


def run_live_cron_seed_and_fetch(
    settings: Settings,
    offline_only: bool = False,
) -> dict:
    """Seed OSEE Product Cards, SOP checklists, built-in verbatim packs, and fetch fresh live topics."""
    repo = LiveHostRepository(settings.database_url)
    repo.init_schema()

    try:
        for card in OSEE_PRODUCT_CARDS_SEED:
            repo.upsert_product_card(card)
        repo.replace_sop_checklists(HOST_SOP_SEED)

        inserted_packs = 0
        for pack in BUILTIN_VERBATIM_LIVE_PACKS:
            _, is_new = repo.insert_material_pack(pack)
            if is_new:
                inserted_packs += 1

        if not offline_only:
            # Fetch 1 fresh Simple Wikipedia + 1 VOA reading passage and turn them into live packs
            sample_node = CurriculumNode(
                code="LIVE-TOPIC-GEN",
                jenjang="SMA",
                fase="F",
                kelas="11",
                topic="Culture and Global Communication",
                cefr_level="B1",
                reading_topics=["Public speaking", "Scholarship", "Tourism in Indonesia"],
            )
            for adapter in (SimpleWikipediaAdapter(settings), VOARSSAdapter(settings)):
                try:
                    fetched = adapter.fetch_for_node(sample_node, max_items=1)
                    for item in fetched:
                        if item.body_markdown and not item.attribution.requires_link_out:
                            live_pack = _synthesize_live_pack_from_open_text(
                                title=item.title,
                                summary=item.summary or "",
                                body_markdown=item.body_markdown,
                                source_name=item.attribution.source_name,
                                source_url=item.attribution.source_url,
                                license_code=item.attribution.license_code,
                                attribution_text=item.attribution.attribution_text,
                                settings=settings,
                            )
                            if live_pack:
                                _, is_new = repo.insert_material_pack(live_pack)
                                if is_new:
                                    inserted_packs += 1
                except Exception as exc:
                    logger.warning("Live source fetch skipped (%s): %s", adapter.source_key, exc)

        # Ensure at least 1 default scheduled session exists for immediate Host preview
        sessions = repo.list_sessions_with_assignments()
        if not sessions:
            today_str = date.today().isoformat()
            tomorrow_str = (date.today() + timedelta(days=1)).isoformat()
            s1 = repo.create_session({
                "session_date": today_str,
                "start_time": "19:00",
                "end_time": "21:00",
                "host_a_name": "Host A (Raka)",
                "host_b_name": "Host B (Dina)",
                "live_title_seo": "Bongkar Kesalahan English & Jebakan TOEFL ITP • osee.co.id",
                "cta_mode": "link_bio",
                "primary_product_code": "TOEFL_ITP",
            })
            s2 = repo.create_session({
                "session_date": tomorrow_str,
                "start_time": "19:00",
                "end_time": "21:00",
                "host_a_name": "Host A (Raka)",
                "host_b_name": "Host B (Dina)",
                "live_title_seo": "Simulasi Interview Kerja English & Trik TOEIC • osee.co.id",
                "cta_mode": "both",
                "primary_product_code": "TOEIC",
            })
            packs = repo.list_material_packs()
            if len(packs) >= 3:
                repo.assign_material_to_session(s1, packs[0]["id"], "jam1_materi")
                repo.assign_material_to_session(s1, packs[1]["id"], "jam1_quiz")
                repo.assign_material_to_session(s1, packs[2]["id"], "jam2_roleplay")
                repo.assign_material_to_session(s2, packs[2]["id"], "jam1_materi")
                if len(packs) >= 4:
                    repo.assign_material_to_session(s2, packs[3]["id"], "jam2_roleplay")

        all_packs = repo.list_material_packs()
        return {
            "status": "success",
            "newly_inserted_packs": inserted_packs,
            "total_material_packs": len(all_packs),
            "product_cards": len(repo.list_product_cards()),
        }
    finally:
        repo.close()
