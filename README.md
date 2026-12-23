# VehicleGuard AI — Intelligent Stolen Vehicle Detection System

**VehicleGuard Command Center** adalah prototipe akademik end-to-end untuk membantu proses
verifikasi kendaraan yang dilaporkan hilang. Sistem menggabungkan database laporan kehilangan,
pipeline Computer Vision / ALPR, pencocokan konservatif, alur verifikasi petugas, dashboard
monitoring, dan audit log.

> **Penting:** ini adalah sistem pendukung verifikasi, **bukan** alat pelacakan publik. Hasil OCR
> dan skor kemiripan **tidak pernah** menjadi bukti otomatis bahwa sebuah kendaraan adalah
> kendaraan curian. Keputusan akhir selalu berada pada petugas berwenang.

---

## 1. Fitur utama

| Modul | Kemampuan |
| --- | --- |
| Lost Vehicle Database | CRUD laporan, foto kendaraan, status laporan & verifikasi, nomor polisi terenkripsi |
| Computer Vision | Deteksi wilayah plat (OpenCV), OCR adapter PaddleOCR/Tesseract, fallback template |
| Vehicle Detection | Hook YOLO opsional (`VG_YOLO_MODEL`), fallback hint/heuristik |
| Matching | Exact hash dan beda 1 karakter, confidence dibatasi, **tidak ada auto-confirm** |
| Alert Management | `POTENTIAL_MATCH → UNDER_REVIEW → CONFIRMED / REJECTED / ESCALATED` |
| Evidence Management | Penyimpanan bukti dengan validasi file & proteksi path traversal |
| Dashboard | Statistik, grafik 14 hari, peta kamera berizin, aktivitas terbaru |
| Map | Leaflet + OpenStreetMap, koordinat hanya untuk petugas berwenang |
| Auth & RBAC | JWT HS256, role `admin` / `officer` / `viewer`, rate limit login |
| Audit Logging | Login, akses bukti, reveal plat, perubahan status, ekspor CSV |
| AI Evaluation | Dataset sintetis, metrik OCR/localisation/matching, `ai/metrics.json` |
| Deployment | Docker Compose (PostgreSQL + FastAPI + Nginx/React) |

---

## 2. Peringatan legal & privasi

Proyek ini **tidak** melakukan scraping Ilmu Semeru, tidak mengambil data pribadi pemilik
kendaraan, dan tidak mengakses CCTV publik tanpa izin. Seluruh data demo dibuat secara sintetis.

Implementasi produksi wajib:

1. Memiliki dasar hukum dan tujuan pemrosesan yang jelas (UU PDP No. 27/2022).
2. Mendapatkan izin tertulis dari pemilik/penanggung jawab kamera.
3. Membatasi akses lokasi, bukti, dan identitas kendaraan hanya untuk petugas berwenang.
4. Menetapkan kebijakan retensi dan penghapusan bukti.
5. Melakukan penilaian dampak pelindungan data pribadi untuk pemrosesan berisiko tinggi.
6. Melibatkan pihak kepolisian/mitra berwenang sebelum integrasi operasional.

Lihat [`docs/privacy.md`](docs/privacy.md) untuk pemetaan pasal dan kontrol teknis.

---

## 3. Arsitektur

```text
┌─────────────────────────────┐        ┌──────────────────────────────┐
│ React + Tailwind + Recharts │        │        FastAPI Backend        │
│ Leaflet Command Center      │◄──────►│  JWT · RBAC · Audit · REST    │
└─────────────────────────────┘        └───────────────┬──────────────┘
                                                       │
                         ┌─────────────────────────────┼───────────────────────────┐
                         │                             │                           │
                 ┌───────▼────────┐          ┌─────────▼─────────┐       ┌─────────▼────────┐
                 │ CV / ALPR      │          │ Matching Engine    │       │ PostgreSQL/SQLite │
                 │ OpenCV · YOLO  │          │ exact + 1-char     │       │ laporan · alert   │
                 │ PaddleOCR/OCR  │          │ conservative cap   │       │ audit · kamera    │
                 └───────┬────────┘          └─────────┬─────────┘       └──────────────────┘
                         │                             │
                 ┌───────▼────────┐          ┌─────────▼─────────┐
                 │ Evidence Store │          │ Human Verification │
                 │ akses teraudit │          │ petugas berwenang  │
                 └────────────────┘          └───────────────────┘
```

Detail: [`docs/architecture.md`](docs/architecture.md) · API: [`docs/api.md`](docs/api.md) ·
Model card: [`docs/model-card.md`](docs/model-card.md) · ERD: [`schemas/postgres.sql`](schemas/postgres.sql).

---

## 4. Menjalankan secara lokal

Prasyarat: Python 3.11+ (diuji 3.13), Node.js 20+ (diuji 24), npm.

### 4.1 Backend

```powershell
cd vehicleguard
python -m pip install -r requirements.txt

cd backend
python seed.py            # data demo sintetis (idempotent)
uvicorn app.main:app --reload --port 8000
```

- API docs: <http://localhost:8000/api/docs>
- Health: <http://localhost:8000/api/health>
- Database default: `backend/data/vehicleguard.db` (SQLite)
- Bukti: `backend/data/evidence/`

Membangun ulang data demo:

```powershell
python seed.py --reset
```

### 4.2 Frontend

```powershell
cd vehicleguard/frontend
npm install
npm run dev
```

Buka <http://localhost:5173>. Vite mem-proxy `/api` ke `http://127.0.0.1:8000`.

Build produksi:

```powershell
npm run build     # menghasilkan frontend/dist
```

Jika `frontend/dist` ada, backend juga menyajikan SPA pada <http://localhost:8000>.

### 4.3 Akun demo

| Role | Email | Password |
| --- | --- | --- |
| Administrator | `admin@vehicleguard.id` | `VehicleGuard#2026` |
| Petugas | `officer@vehicleguard.id` | `VehicleGuard#2026` |
| Analis (read-only) | `viewer@vehicleguard.id` | `VehicleGuard#2026` |

> Ganti password dan secret sebelum deployment. Jangan gunakan kredensial demo di produksi.

---

## 5. Docker Compose

```powershell
cd vehicleguard
Copy-Item .env.example .env
# edit .env: isi VG_JWT_SECRET, VG_PLATE_SECRET, POSTGRES_PASSWORD
docker compose up --build
```

- Dashboard: <http://localhost:8080>
- API: <http://localhost:8000/api/docs>
- PostgreSQL: volume `pgdata`, schema awal dari `schemas/postgres.sql`
- Bukti: volume `evidence` (`/data/evidence`)

Seed otomatis dijalankan saat container backend mulai (aman untuk diulang).

---

## 6. Struktur proyek

```text
vehicleguard/
├── backend/
│   ├── app/
│   │   ├── config.py          # env, path, limit upload
│   │   ├── database.py        # SQLAlchemy engine/session
│   │   ├── models.py          # 6 tabel inti
│   │   ├── security.py        # password, JWT, enkripsi plat, normalisasi
│   │   ├── deps.py            # current user & RBAC
│   │   ├── schemas.py         # Pydantic request models
│   │   ├── vision/
│   │   │   ├── pipeline.py    # localisation + quality gate
│   │   │   ├── ocr.py         # PaddleOCR/Tesseract/template OCR
│   │   │   ├── synthetic.py   # generator frame demo
│   │   │   └── font.py
│   │   ├── services/
│   │   │   ├── matching.py    # exact + 1 karakter, cap confidence
│   │   │   ├── serializers.py # masking/redaction
│   │   │   ├── storage.py     # validasi file & path traversal
│   │   │   └── audit.py
│   │   ├── routers/           # auth, vehicles, cameras, detections,
│   │   │                      # alerts, dashboard, audit
│   │   └── main.py
│   ├── seed.py
│   ├── tests/                 # 37 pytest
│   └── Dockerfile
├── frontend/
│   ├── src/pages/             # Login, Dashboard, Vehicles, DetectionLab,
│   │                          # Alerts, Cameras, Audit
│   ├── src/components/
│   ├── src/context/
│   └── Dockerfile + nginx.conf
├── ai/
│   ├── generate_dataset.py    # dataset sintetis berlisensi bebas
│   ├── evaluate.py            # metrik & metrics.json
│   ├── track_mlflow.py        # logging eksperimen opsional
│   ├── metrics.json
│   └── dataset/               # manifest.csv + lost_vehicles_demo.csv
├── schemas/postgres.sql
├── docs/
├── docker-compose.yml
└── requirements.txt
```

---

## 7. Pipeline Computer Vision

1. **Input** — frame sintetis, gambar yang diunggah, atau hook video/webcam pada implementasi lanjutan.
2. **Plate localisation** — contour + bright-region candidates (OpenCV). Beberapa kandidat diuji.
3. **OCR** — adapter berurutan: PaddleOCR → Tesseract → template OCR.
4. **Constrained decoding** — format Indonesia `[A-Z]{1,2} [0-9]{1,4} [A-Z]{0,3}`, koreksi lookalike
   (`O/0`, `I/1`) dan penalti topologi (mis. `C` vs `O`).
5. **Quality gate** — confidence gabungan; matching hanya berjalan jika OCR ≥ 0.45.
6. **Matching** — hash exact, atau beda 1 karakter dengan confidence ≤ 0.64.
7. **Alert** — selalu `POTENTIAL_MATCH`; petugas memulai review, memverifikasi, menolak, atau eskalasi.

### Kebijakan confidence

| Kondisi | Confidence maksimum | Tindakan |
| --- | --- | --- |
| Hash plat exact | 0.97 | `POTENTIAL_MATCH`, wajib review |
| Beda 1 karakter | 0.64 | `POTENTIAL_MATCH`, wajib review |
| OCR < 0.45 | — | Tidak ada matching |
| Status akhir | — | Hanya `verify` petugas → `CONFIRMED` |

Tidak ada jalur kode yang menetapkan `CONFIRMED` secara otomatis.

---

## 8. Evaluasi AI

Dataset sintetis 60 frame (mobil & motor, campuran noise, blur, exposure):

```powershell
cd vehicleguard
python ai/generate_dataset.py --count 60
python ai/evaluate.py
```

Hasil tersimpan di [`ai/metrics.json`](ai/metrics.json):

| Metrik | Nilai |
| --- | --- |
| OCR exact match (ground-truth crop) | **95.0%** |
| End-to-end exact match (auto localisation) | **91.7%** |
| Character accuracy | **98.6%** |
| Plate localisation mean IoU | **0.888** |
| Matching false positive rate (altered plates) | **0.0%** |
| Latency rata-rata per frame (2 analisis) | ± 345 ms |

Catatan: dataset sintetis mengukur kelayakan pipeline, bukan performa lapangan. Untuk produksi,
instal PaddleOCR, gunakan footage berizin, dan validasi pada kondisi nyata (malam, hujan, sudut
ekstrem, plat kotor).

Logging MLflow opsional:

```powershell
python ai/track_mlflow.py    # memerlukan `pip install mlflow`
```

---

## 9. Pengujian

```powershell
cd vehicleguard/backend
python -m pytest -q
```

Cakupan: normalisasi & enkripsi plat, JWT, RBAC, redaksi lokasi kamera, threshold matching,
alur alert (termasuk penolakan `verify` sebelum review), validasi upload, akses bukti teraudit,
dan ekspor audit CSV.

Status terakhir: **37 passed**.

---

## 10. Endpoint API (ringkas)

| Method | Endpoint | Akses |
| --- | --- | --- |
| POST | `/api/auth/login` | publik (rate limited) |
| GET | `/api/auth/me` | terautentikasi |
| GET/POST | `/api/vehicles` | baca: semua · tulis: staff |
| GET/PATCH | `/api/vehicles/{id}` | baca: semua · ubah: staff |
| POST | `/api/vehicles/{id}/reveal` | staff |
| GET | `/api/cameras` | semua (lokasi diredaksi untuk viewer) |
| POST/PATCH | `/api/cameras` | admin |
| POST | `/api/detections/demo` | staff |
| POST | `/api/detections/analyze` | staff |
| POST | `/api/detections/simulate` | staff |
| GET | `/api/detections/{id}/evidence` | staff + audit |
| GET | `/api/alerts` | staff |
| POST | `/api/alerts/{id}/review` | staff |
| GET | `/api/dashboard/summary` | semua |
| GET | `/api/audit` · `/api/audit/export.csv` | admin |

Dokumentasi lengkap: [`docs/api.md`](docs/api.md) atau Swagger `/api/docs`.

---

## 11. Batasan & roadmap

Batasan saat ini:

- Demo menggunakan SQLite dan template OCR; PaddleOCR/YOLO belum terpasang secara default.
- Pemrosesan video/webcam real-time belum disertakan sebagai UI; API menerima frame/gambar.
- Dataset evaluasi sepenuhnya sintetis; belum ada validasi lapangan.
- Integrasi resmi Ilmu Semeru/Satu Data Polri memerlukan perjanjian dan izin.

Roadmap:

1. Pasang PaddleOCR + YOLOv8 dan latih ulang pada data berizin.
2. Worker antrean (Celery/RQ) untuk video streaming dan batch processing.
3. Object storage (S3/MinIO) dengan enkripsi at-rest dan lifecycle policy.
4. MFA, SSO institusi, dan manajemen sesi lanjutan.
5. MLflow model registry + monitoring drift.
6. Uji penetrasi dan penilaian dampak pelindungan data (DPIA).
7. Integrasi resmi dengan mitra kepolisian setelah izin dan prosedur terpenuhi.

---

## 12. Lisensi & kredit

Prototipe akademik. Seluruh gambar, plat, kamera, dan laporan pada demo dihasilkan secara lokal
dan bersifat fiktif. Tidak ada data pribadi atau rekaman CCTV nyata yang disertakan.
