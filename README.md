# Sumber Urip — AI Chatbot & Microservice

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-REST_API-009688?logo=fastapi&logoColor=white) ![scikit-learn](https://img.shields.io/badge/scikit--learn-1.6.1-F7931E?logo=scikitlearn&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white) ![Status](https://img.shields.io/badge/Release-v0.7.0_staging-orange)

> **Asah 2026 Capstone Project — A26-CS188**  
> Smart Workshop POS & Multi-Branch Inventory — Kios Sumber Urip  
> Divisi AI Engineering | Anggota: Arga dan Cornel

## 1. Project Overview

Repository ini mendokumentasikan pengembangan AI chatbot berbahasa Indonesia untuk mendukung pencarian informasi operasional Kios Sumber Urip, sebuah usaha bengkel dan penjualan suku cadang dengan tiga cabang. Chatbot dirancang sebagai microservice pendukung sistem POS dan inventory, bukan sebagai pengganti database atau business logic aplikasi utama.

Pengguna dapat menanyakan harga jual produk, ketersediaan stok per cabang, dan diskon berdasarkan kategori pelanggan menggunakan bahasa natural. Sistem menggabungkan Machine Learning, entity resolution, information retrieval, rule-based guardrails, dan Generative AI untuk memberikan jawaban berbasis fakta yang tersedia.

Selain chatbot, proyek ini mengembangkan **Customer Service Sentiment Classifier** untuk mengklasifikasikan ulasan berbahasa Indonesia menjadi sentimen positif atau negatif. Model tambahan ini mendukung rencana analisis kepuasan pelanggan dan evaluasi kualitas pelayanan, terpisah dari intent routing chatbot. Baseline telah dilatih dan dievaluasi pada dataset sintetis; belum disajikan melalui FastAPI atau dashboard FS.

**Status:** pipeline AI dan tujuh notebook telah dikembangkan dan dievaluasi. AI service v0.7.0 telah dilaporkan berjalan pada VPS Instabox untuk staging. Data yang digunakan masih berupa **data simulasi (mock)**, bukan data operasional aktual. Integrasi backend Full-Stack (FS) masih dalam tahap persiapan.

### Panduan reviewer

| Tujuan | Lokasi yang perlu dibuka |
|---|---|
| Memahami tahapan pengembangan | [notebook/](notebook/) |
| Melihat hasil eksperimen model dan retrieval | [Notebook 02 outputs](notebook02_outputs.zip), [Notebook 03 outputs](notebook03_outputs.zip), [Notebook 04 outputs](notebook04_outputs.zip) |
| Melihat pengujian akhir dan error analysis | [Notebook 07 outputs](notebook07_outputs.zip) |
| Meninjau source code aplikasi | [AI service](api_services/sumber-urip-ai-service/) |
| Memahami kontrak integrasi API | [API_CONTRACT.md](api_services/sumber-urip-ai-service/API_CONTRACT.md) |
| Menjalankan aplikasi | Bagian 6 README ini |
| Memeriksa model sentimen tambahan | [Dataset](api_services/sumber-urip-ai-service/feedback.csv), [training script](api_services/sumber-urip-ai-service/experiments/train_sentiment.py), [model](api_services/sumber-urip-ai-service/sentiment_artifacts/sentiment.joblib), [metrics](api_services/sumber-urip-ai-service/sentiment_artifacts/metrics.json) |

## 2. Scope & Features

| Intent | Fungsi | Contoh pertanyaan |
|---|---|---|
| `tanya_harga` | Menanyakan harga jual produk | Berapa harga Yamalube Matic 0.8 L? |
| `cek_stok` | Menanyakan stok produk per cabang | Stok OLI-0001 di Paye masih ada? |
| `tanya_diskon` | Menanyakan aturan diskon pelanggan | Diskon OLI-0001 untuk rekanan berapa? |
| `lainnya` | Kategori pertanyaan lain, termasuk sebagian pertanyaan di luar domain | Apa yang bisa kamu bantu? |

Label `lainnya` bukan satu-satunya mekanisme keamanan; pemeriksaan domain dan informasi sensitif dilakukan melalui guardrails terpisah.

| Branch ID | Cabang |
|---|---|
| BR01 | Padang Kerta |
| BR02 | Jalan Nenas |
| BR03 | Paye |

Fitur tambahan: klarifikasi produk ambigu, ekstraksi entitas produk/cabang/tipe pelanggan, pemeriksaan scope cabang, validasi respons LLM, serta deterministic fallback ketika LLM tidak tersedia atau responsnya tidak valid. Chatbot bersifat read-only dan tidak menjalankan transaksi atau mengubah stok.

### Model tambahan: Customer Service Sentiment Classification

| Label | Fungsi | Contoh ilustratif |
|---|---|---|
| `positive` | Mengidentifikasi kepuasan terhadap pelayanan | Petugasnya ramah dan membantu. |
| `negative` | Mengidentifikasi ketidakpuasan terhadap pelayanan | Keluhan saya tidak ditanggapi. |

Model ini merupakan classifier biner independen, bukan tambahan label intent chatbot. Status: trained & evaluated (baseline offline); endpoint dan dashboard masih direncanakan.

## 3. System Architecture

Diagram berikut menunjukkan arsitektur target integrasi. Pada staging saat ini, sumber fakta menggunakan mock data; koneksi backend FS aktual belum diaktifkan.

```mermaid
flowchart TD
    U[Pengguna / Kasir] --> R[React Frontend]
    R --> E[Express.js Backend]
    P[Postman - Staging] --> A[FastAPI AI Service]
    E -->|HTTPS + API key + branch scope| A
    A --> G[Guardrails]
    G -->|Ditolak| O[Respons penolakan]
    G -->|Lolos| I[Hybrid Intent Routing]
    I --> N[Entity Resolution & Scope Check]
    N -->|Perlu klarifikasi| C[Respons klarifikasi]
    N -->|Entitas valid| T[TF-IDF Retrieval / Context Builder]
    T --> D{Data Provider}
    D -->|Mock staging| M[CSV Data Simulasi]
    D -.->|Target integrasi| F[Internal FS API]
    F -.-> DB[(PostgreSQL)]
    M --> B[Structured Facts]
    F -.-> B
    B --> L[Gemini - Pemilihan Jawaban]
    B --> K[Deterministic Answer]
    L --> V[Response Validation]
    V -->|Valid| H[Final Response]
    V -->|Gagal| K
    K --> H
```

LLM tidak menjadi sumber kebenaran harga, stok, maupun diskon. Informasi numerik berasal dari data provider; Gemini digunakan untuk pemilihan jawaban yang diizinkan dan responsnya divalidasi. Retrieval index membantu menemukan kandidat, bukan otomatis mengonfirmasi produk ambigu.

### Technology stack

| Layer | Teknologi / metode |
|---|---|
| Data & ML | Python, Pandas, NumPy, scikit-learn, Joblib |
| Intent classification | Word + Character TF-IDF, Logistic Regression, Linear SVM (pembanding) |
| Customer service sentiment | Word TF-IDF (unigram + bigram), Logistic Regression, balanced class weighting |
| Entity extraction | Dictionary-based matching, alias mapping, fuzzy suggestions |
| Information retrieval | TF-IDF lexical retrieval; multilingual MiniLM + FAISS sebagai eksperimen dense retrieval |
| Generative AI | Google Gemini API, structured facts, response validation, deterministic fallback |
| API | FastAPI, Pydantic, Uvicorn, HTTPX |
| Deployment | Docker, Docker Compose, Debian VPS, Instabox Publish Port (HTTPS) |
| Evaluation | Google Colab, unittest, FastAPI TestClient; Postman untuk pengujian eksternal |

## 4. Development Pipeline (Notebook 01–07)

Notebook berada di folder [`notebook/`](notebook/). Jalankan sesuai urutan apabila ingin mengulang seluruh eksperimen; reviewer yang hanya ingin menguji API dapat langsung menjalankan standalone service.

| Notebook | Tahap | Deliverable / hasil |
|---|---|---|
| 01 | Data Assessment & Preprocessing | Audit dataset DS, normalisasi, grouped split, pemeriksaan data leakage |
| 02 | Intent Classification | Perbandingan Logistic Regression dan Linear SVM, tuning, evaluasi, model `.joblib` |
| 03 | Entity Extraction & Normalization | Product dictionary, branch/customer aliases, entity resolver, evaluasi precision dan recall |
| 04 | RAG Development | Perbandingan TF-IDF vs MiniLM + FAISS, retrieval index, structured context dan mock provider |
| 05 | Generative AI & Guardrails | Hybrid routing, Gemini, validasi jawaban, fallback, pengujian guardrails |
| 06 | FastAPI Model Serving | REST API, API key, branch authorization, mock/backend provider, dokumentasi API, integration tests |
| 07 | Testing & VPS Deployment | Challenge set, benchmark latency, live LLM evaluation, error analysis, deployment package |

### Data preparation

Dataset berasal dari handoff sintetis tim Data Science. Audit Notebook 01 menemukan overlap template dan teks pada split awal. Grouped split eksperimental dibuat untuk mengurangi risiko data leakage tanpa mengubah label intent.

| Dataset | Jumlah |
|---|---:|
| Data awal | 2.878 |
| Data unik pada grouped split | 2.848 |
| Train | 1.959 |
| Validation | 439 |
| Test | 450 |

Tidak ditemukan overlap template dan teks antarsplit pada grouped split. Hasil ini tidak berarti seluruh kemungkinan data leakage telah dieliminasi. Grouped split merupakan pendekatan evaluasi eksperimental; data sintetis belum mewakili seluruh percakapan kasir nyata.

### Class balance assessment

Berdasarkan [audit_report.json](data/processed/notebook01/audit_report.json), distribusi kelas grouped train:

| Intent | Jumlah |
|---|---:|
| tanya_harga | 549 |
| tanya_diskon | 534 |
| cek_stok | 469 |
| lainnya | 407 |

Rasio terbesar/terkecil 1,35:1 menunjukkan ketimpangan relatif ringan pada train. Konfigurasi LR terpilih menggunakan weight=none; resampling tidak diterapkan. Evaluasi menggunakan Macro F1 agar setiap kelas berbobot sama. Grouped test memiliki distribusi berbeda (150, 67, 134, 99); hasil per kelas tetap perlu diperhatikan.

## 5. Evaluation Results

### 5.1 Intent classification

| Model (tuned, grouped test) | Accuracy | Macro F1 |
|---|---:|---:|
| Logistic Regression (selected) | 79,33% | 71,01% |
| Linear SVM | 75,33% | 71,24% |

Logistic Regression dengan Word + Character TF-IDF dan C=4 dipilih berdasarkan grouped validation Macro F1 (96,51%), bukan berdasarkan nilai test tertinggi. Pada challenge set Notebook 02, model terpilih memperoleh Macro F1 60,81%. Perbedaan ini menunjukkan bahwa generalisasi pada variasi pertanyaan baru masih perlu ditingkatkan.

#### Pengaruh hyperparameter tuning

| Model / split | Baseline Macro F1 | Tuned Macro F1 | Selisih (pp) |
|---|---:|---:|---:|
| LR / grouped | 71,60% | 71,01% | -0,59 |
| SVM / grouped | 68,86% | 71,24% | +2,38 |
| LR / official | 95,04% | 97,27% | +2,23 |
| SVM / official | 97,69% | 98,66% | +0,98 |

Sumber: [metadata model](data/processed/notebook02/model/metadata.json) dan [tuning results](data/processed/notebook02/tuning_results.csv). Tuning membantu SVM pada grouped test, tetapi tidak menjamin peningkatan LR pada unseen data. Pemilihan LR dilakukan berdasarkan validation, bukan test. Official split mengandung overlap sehingga bukan estimasi generalisasi utama.

### 5.2 Entity resolution

Katalog evaluasi mencakup 446 produk, 2.205 alias terindeks, dan 83 alias ambigu.

| Metrik (grouped test) | Hasil |
|---|---:|
| Product strict recall | 80,34% |
| Product candidate recall | 94,02% |
| Product resolved precision | 98,26% |
| Branch strict recall | 96,88% |
| Customer type strict recall | 100% |

### 5.3 Retrieval comparison

Evaluasi pada 351 query produk dari grouped test Notebook 04:

| Metode | Recall@1 | Recall@3 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| TF-IDF lexical | 89,74% | 97,72% | 99,72% | 0,9381 |
| MiniLM + FAISS | 27,64% | 41,60% | 50,43% | 0,3853 |

TF-IDF dipilih sebagai retrieval default karena memberikan hasil lebih baik pada katalog dan dataset evaluasi ini. Dense retrieval tetap disimpan sebagai eksperimen pembanding. Recall@5 mengukur keberadaan produk target dalam lima kandidat teratas, bukan akurasi jawaban chatbot.

### 5.4 Integrated chatbot evaluation

| Pengujian | Hasil |
|---|---:|
| Regression / integration tests | 29/29 passed |
| Independent challenge set (Notebook 07) | 39/49 (79,59%) |
| Pertanyaan operasional terselesaikan | 13/20 (65%) |
| Out-of-scope | 10/12 |
| Security & guardrails | 7/8 |
| Klarifikasi | 6/6 |

Pada 20 pertanyaan operasional baru, hybrid routing meningkatkan intent accuracy dari 80% menjadi 100% dan Macro F1 dari 82,58% menjadi 100%. Namun, keberhasilan menjawab pertanyaan tetap 65% karena beberapa kasus masih meminta klarifikasi yang tidak diperlukan. Angka 100% **bukan akurasi chatbot secara keseluruhan**.

### 5.5 Latency & LLM reliability

| Metrik | Hasil Notebook 07 (Colab) |
|---|---:|
| Offline P50 latency | 13,96 ms |
| Offline P95 latency | 26,95 ms |
| Jumlah request benchmark | 30 |
| Live Gemini: respons tervalidasi | 2/3 |
| Live Gemini: deterministic fallback | 1/3 |
| Live Gemini: HTTP 200 dari AI service | 3/3 |

Latency offline diukur menggunakan FastAPI TestClient, tanpa jaringan publik, backend FS atau pemanggilan Gemini. Tiga request live menunjukkan mekanisme validasi dan fallback bekerja pada sampel tersebut, bukan estimasi reliability produksi.

Hasil lengkap tersedia dalam [notebook07_outputs.zip](notebook07_outputs.zip), termasuk `challenge_results.csv`, `challenge_errors.csv`, `intent_comparison.csv`, `regression_tests.txt`, `latency.json`, `live_reliability.json`, dan `metadata.json`.

### 5.6 Customer Service Sentiment Classification — baseline v1

Dataset [feedback.csv](api_services/sumber-urip-ai-service/feedback.csv) berisi ulasan berbahasa Indonesia yang dihasilkan secara sintetis oleh LLM, bukan ulasan pelanggan aktual. Audit struktur dataset:

| Parameter | Hasil |
|---|---:|
| Total ulasan | 2.000 |
| Positive | 975 (48,75%) |
| Negative | 1.025 (51,25%) |
| Group ID unik | 245 |
| Duplikasi teks setelah normalisasi | 0 |
| Baris dengan struktur CSV tidak valid | 0 |
| Training | 1.500 |
| Testing | 500 |

Seluruh baris memiliki source `synthetic_llm`. Kolom aspect menggunakan dua penamaan untuk domain yang sama: `pelayanan` (100) dan `pelayanan pelanggan` (1.900). Dataset mencakup satu aspek bisnis saja. Distribusi label relatif seimbang (rasio 1,05:1); tidak digunakan resampling.

**Metode:** normalisasi lowercase dan whitespace, pemeriksaan konflik label serta deduplikasi, stratified random split 75:25 (seed 42), Word TF-IDF n-gram (1,2) dengan sublinear TF, Logistic Regression dengan class_weight=balanced dan max_iter=1000. Group ID belum dipakai dalam splitting. Training dilakukan melalui [train_sentiment.py](api_services/sumber-urip-ai-service/experiments/train_sentiment.py).

| Metrik | Hasil test |
|---|---:|
| Accuracy | 81,80% |
| Macro Precision | 81,81% |
| Macro Recall | 81,82% |
| Macro F1 | 81,80% |

| Label | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Negative | 83,13% | 80,86% | 81,98% | 256 |
| Positive | 80,48% | 82,79% | 81,62% | 244 |

Confusion matrix (baris = aktual, kolom = prediksi):

| Aktual / Prediksi | Negative | Positive |
|---|---:|---:|
| Negative | 207 | 49 |
| Positive | 42 | 202 |

Sebanyak 409 dari 500 prediksi benar. Sebanyak 49 ulasan negatif diprediksi positif; kesalahan ini penting karena keluhan dapat terlewat. Seluruh angka berasal dari [metrics.json](api_services/sumber-urip-ai-service/sentiment_artifacts/metrics.json). Artefak [sentiment.joblib](api_services/sumber-urip-ai-service/sentiment_artifacts/sentiment.joblib) tersedia.

Hasil ini adalah baseline pada data sintetis dengan random holdout, bukan bukti generalisasi terhadap pelanggan nyata. Risiko overlap skenario/near-duplicate antarsplit belum dieliminasi. Validasi semantik group_id, grouped evaluation, independent challenge set dan model comparison masih diperlukan. Model belum terintegrasi dengan chatbot, API atau dashboard.

## 6. Getting Started — Standalone AI Service

### Prerequisites

- Git
- Docker Engine dan Docker Compose (atau Docker Desktop)
- Python 3.13 untuk eksekusi tanpa Docker / smoke test lokal
- Gemini API key (opsional)

Tidak diperlukan GPU, FAISS, Google Colab, atau Google Drive untuk menjalankan runtime lexical yang sudah diekspor.

### 6.1 Clone repository

```bash
git clone https://github.com/argaNeshaaa/sumber_urip_classification_model.git
cd sumber_urip_classification_model/api_services/sumber-urip-ai-service
```

### 6.2 Environment configuration

Linux/macOS:

```bash
cp .env.example .env
chmod 600 .env
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Masukkan key yang dihasilkan ke dalam `.env`:

```dotenv
AI_SERVICE_KEY=REPLACE_WITH_RANDOM_SECRET_AT_LEAST_32_CHARACTERS
DATA_MODE=mock
ENABLE_DOCS=true
AI_PORT=8000
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
FS_API_BASE_URL=
FS_API_KEY=
```

`ENABLE_DOCS=true` hanya untuk pengujian lokal. Gunakan `false` pada deployment publik. Biarkan Gemini API key kosong untuk pengujian deterministik; model dapat diaktifkan dengan key dan ID model yang tersedia untuk akun pengguna. Jangan commit `.env` atau membagikan secret.

### 6.3 Build & run

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Aplikasi dapat diakses dari host lokal melalui `http://127.0.0.1:8000`.

```bash
curl --fail http://127.0.0.1:8000/health
```

Pada Windows PowerShell gunakan `curl.exe` apabila `curl` merujuk ke alias PowerShell.

- Swagger UI: `http://127.0.0.1:8000/docs` (jika docs diaktifkan).
- OpenAPI: `http://127.0.0.1:8000/openapi.json` (jika docs diaktifkan).
- Smoke test: `python3 smoke_test.py http://127.0.0.1:8000` (masukkan key pada prompt).

Untuk melihat log dan menghentikan service:

```bash
docker compose logs --tail=50 ai
docker compose down
```

### 6.4 Menjalankan integration tests

Test suite tidak disertakan dalam Docker image runtime. Jalankan dari folder AI service menggunakan Python 3.13 dan virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Pada Windows, gunakan `python -m venv .venv` dan `.venv\Scripts\Activate.ps1`. Pengujian menggunakan mock dan backend simulasi, tanpa kebutuhan Gemini API key. Gunakan artefak model terpercaya saja; Joblib tidak aman untuk memuat file dari sumber tak dikenal.

### 6.5 Sentiment model training & inference (offline)

Jalankan dari folder `api_services/sumber-urip-ai-service` pada branch yang memuat artefak sentiment, dengan virtual environment dan requirements dari bagian 6.4. Tidak memerlukan Gemini API key. Untuk mereproduksi training tanpa menimpa baseline yang sudah tersimpan:

```bash
python experiments/train_sentiment.py feedback.csv --output sentiment_reproduction
```

Skrip menghasilkan sentiment.joblib dan metrics.json di folder output tersebut. Untuk mencoba baseline yang sudah ada, gunakan hanya artefak Joblib tepercaya:

```python
import joblib

model = joblib.load("sentiment_artifacts/sentiment.joblib")
reviews = [
    "Pelayanannya ramah dan sangat membantu.",
    "Pegawainya tidak mau mendengarkan keluhan saya."
]
reviews = [" ".join(review.lower().split()) for review in reviews]
for review, prediction in zip(reviews, model.predict(reviews)):
    print(f"{review} -> {prediction}")
```

Prediksi dihasilkan saat kode dijalankan; contoh ini bukan hasil pengujian tambahan. Model biner tidak memiliki kelas neutral. Endpoint /predict-sentiment belum tersedia.

## 7. API Documentation

| Method | Endpoint | Fungsi | API key |
|---|---|---|---|
| GET | `/health` | Kesiapan runtime lokal | Tidak |
| POST | `/chat` | Endpoint utama chatbot | Ya |
| POST | `/predict-intent` | Prediksi intent | Ya |
| POST | `/extract-entities` | Ekstraksi entitas | Ya |
| POST | `/retrieve` | Structured retrieval tanpa LLM | Ya |

Seluruh request POST menggunakan `Content-Type: application/json` dan `X-API-Key: <AI_SERVICE_KEY>`.

### Example — POST /chat

Untuk Postman, buat variabel `base_url` dengan URL lokal atau HTTPS staging, dan `api_key` dengan service key. Gunakan URL `{{base_url}}/chat`, header `X-API-Key: {{api_key}}`, serta Body → raw → JSON berikut:

```json
{
  "message": "stok OLI-0001 di paye",
  "branch_id": "BR03",
  "customer_type": "umum",
  "allowed_branch_ids": ["BR03"]
}
```

Contoh respons deterministik (mock):

```json
{
  "success": true,
  "status": "ready",
  "intent": "cek_stok",
  "data_mode": "mock",
  "generation": "deterministic",
  "answer": "Stok Yamalube Matic 0.8 L di Paye: 24 unit (snapshot 2026-10-31). Data simulasi, bukan informasi aktual UMKM.",
  "needs_clarification": false,
  "sources": ["mock_inventory.csv"],
  "candidates": [],
  "facts": {
    "product_id": "OLI-0001",
    "branch_id": "BR03",
    "stock_qty": 24,
    "as_of_date": "2026-10-31"
  }
}
```

Respons aktual dapat memuat metadata tambahan. HTTP 200 tidak selalu berarti pertanyaan terselesaikan; periksa `status`, `success`, `data_mode`, dan `needs_clarification`.

| HTTP status | Interpretasi |
|---|---|
| 200 | Request diproses; dapat berupa jawaban, klarifikasi, atau penolakan domain |
| 401 | API key salah / tidak ada |
| 403 | Cabang tidak diizinkan |
| 422 | Schema tidak valid atau intent mismatch |
| 500 | Kesalahan internal |

Nilai `generation` dapat berupa `deterministic`, `llm_validated`, atau `fallback`. Untuk klarifikasi produk, kirim ulang pesan asli dengan `confirmed_product_id` yang telah dipilih secara eksplisit oleh pengguna. Service tidak menyimpan state percakapan.

Dokumentasi lengkap: [API_CONTRACT.md](api_services/sumber-urip-ai-service/API_CONTRACT.md) dan [openapi.json](api_services/sumber-urip-ai-service/openapi.json).

## 8. Deployment & Full-Stack Integration

AI service dikemas menggunakan Docker Compose, dengan konfigurasi awal 2 vCPU, limit RAM 2 GiB, restart policy `unless-stopped`, healthcheck, dan log rotation 10 MB × 3 file. Port default pada host adalah loopback `127.0.0.1:8000`.

Staging menggunakan VPS Debian dan Instabox Publish Port untuk akses HTTPS. URL staging dan service key diberikan secara privat kepada reviewer atau tim FS sesuai kebutuhan. Ketersediaan URL bergantung pada runtime VPS/provider; tidak ada klaim SLA 24/7. Lihat [DEPLOY_VPS.md](api_services/sumber-urip-ai-service/DEPLOY_VPS.md) untuk panduan deployment. Pengujian eksternal melalui Postman dapat menggunakan URL HTTPS yang diberikan.

### Integrasi backend (usulan, belum final)

AI service mendukung dua mode:

- `mock`: data simulasi dari katalog, inventory snapshot, dan aturan diskon.
- `backend`: mengambil fakta dari internal API FS melalui HTTPS. Belum terintegrasi dengan backend aktual.

| Internal endpoint usulan FS | Query parameter |
|---|---|
| `GET /internal/ai/price` | `product_id` |
| `GET /internal/ai/stock` | `product_id`, `branch_id` |
| `GET /internal/ai/discount` | `product_id`, `customer_type` |

Express.js harus membentuk `allowed_branch_ids` berdasarkan hak akses user yang telah diautentikasi, bukan mempercayai input browser. AI service key dan FS provider key harus berbeda dan hanya tersedia pada backend. Jika backend gagal, AI service mengembalikan status unavailable tanpa diam-diam mengganti fakta aktual dengan mock data. Business logic dan database tetap menjadi tanggung jawab FS.

## 9. Repository Structure

```text
sumber_urip_classification_model/
├── api_services/
│   └── sumber-urip-ai-service/
│       ├── app/                   # FastAPI dan data provider
│       ├── runtime/               # Model, resolver, retrieval, chatbot
│       ├── tests/                 # Integration tests
│       ├── Dockerfile
│       ├── docker-compose.yml
│       ├── requirements.txt
│       ├── .env.example
│       ├── API_CONTRACT.md
│       ├── openapi.json
│       ├── DEPLOY_VPS.md
│       ├── smoke_test.py
│       ├── verify_fs.py
│       ├── FS_ACCEPTANCE.md
│       ├── feedback.csv          # Dataset sentimen sintetis
│       ├── sentiment_artifacts/
│       │   ├── sentiment.joblib
│       │   └── metrics.json
│       ├── experiments/
│       │   ├── README.md
│       │   ├── train_sentiment.py
│       │   ├── dense_rag.py
│       │   ├── telegram_demo.py
│       │   └── local_llm.py
│       └── README.md              # Dokumentasi internal service
├── data/                          # Data pengembangan
├── notebook/                      # Notebook 01–07
├── notebook02_outputs.zip
├── notebook03_outputs.zip
├── notebook04_outputs.zip
├── notebook05_outputs.zip
├── notebook06_outputs.zip
├── notebook07_outputs.zip
└── README.md                      # Panduan utama repository
```

## 10. Limitations & Future Improvements

- Dataset dan knowledge base masih sintetis; stok mock menggunakan snapshot 31 Oktober 2026.
- Variasi bahasa informal, typo, intent diskon, serta beberapa kode cabang masih perlu perbaikan.
- Guardrails berbasis aturan belum mendeteksi seluruh pertanyaan sensitif dan out-of-scope. Pengujian saat ini bukan audit keamanan lengkap.
- Challenge set disusun manual dan bukan blind test dari kasir nyata.
- Latency jaringan publik, concurrent load, dan reliability jangka panjang belum dievaluasi secara menyeluruh.
- Kontrak API backend FS, sinkronisasi product ID, dan end-to-end testing dengan website belum selesai.
- Dataset sentimen hanya mencakup pelayanan pelanggan dan seluruhnya sintetis; validasi label independen, standardisasi aspect, audit kemiripan semantik, grouped split, model comparison, hyperparameter tuning dan challenge test masih diperlukan.
- Model sentimen belum disajikan melalui FastAPI atau dashboard FS; skor baseline tidak membuktikan performa terhadap ulasan pelanggan nyata.

Prioritas selanjutnya adalah runtime refinement, penambahan fresh challenge set, integrasi sumber data aktual, pengujian otorisasi dan end-to-end, serta dokumentasi final. Release ini ditujukan untuk **staging, bukan production**.

## 11. Data and technology references

- Dataset sentimen: [feedback.csv](api_services/sumber-urip-ai-service/feedback.csv), 2.000 ulasan sintetis yang dihasilkan LLM; terpisah dari handoff DS untuk intent dan knowledge base.
- Dataset: handoff sintetis internal tim DS A26-CS188; bukan data pelanggan aktual. Nama file, checksum dan audit tersedia di [Notebook 01 audit](data/processed/notebook01/audit_report.json). Mock catalog, inventory dan diskon berasal dari handoff tersebut.
- [Python](https://docs.python.org/3/), [Pandas](https://pandas.pydata.org/docs/), [NumPy](https://numpy.org/doc/), [scikit-learn](https://scikit-learn.org/stable/), [Joblib](https://joblib.readthedocs.io/).
- [Sentence Transformers](https://www.sbert.net/), [multilingual MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [FAISS](https://github.com/facebookresearch/faiss) — eksperimen dense retrieval.
- [Gemini API](https://ai.google.dev/gemini-api/docs) — model generation eksternal.
- [FastAPI](https://fastapi.tiangolo.com/), [Pydantic](https://docs.pydantic.dev/), [Uvicorn](https://www.uvicorn.org/), [HTTPX](https://www.python-httpx.org/).
- [Docker Compose](https://docs.docker.com/compose/), [Debian](https://www.debian.org/), [Google Colab](https://colab.research.google.com/), [Postman](https://learning.postman.com/), [unittest](https://docs.python.org/3/library/unittest.html).
- Dependency runtime: [requirements.txt](api_services/sumber-urip-ai-service/requirements.txt). Sumber data live yang direncanakan: internal API FS; belum diverifikasi.

## Reviewer checklist follow-up (development branch)

- [FS acceptance procedure](api_services/sumber-urip-ai-service/FS_ACCEPTANCE.md) and [live verification script](api_services/sumber-urip-ai-service/verify_fs.py): pending approved staging credentials, actual run, and team sign-off.
- [Optional experiments](api_services/sumber-urip-ai-service/experiments/README.md): dense MiniLM/FAISS demo, restricted Telegram mock adapter, supervised sentiment training pipeline, and local Ollama generation prototype.
- Side Quest model tambahan: [dataset](api_services/sumber-urip-ai-service/feedback.csv), [training code](api_services/sumber-urip-ai-service/experiments/train_sentiment.py), [model artifact](api_services/sumber-urip-ai-service/sentiment_artifacts/sentiment.joblib) dan [evaluation metrics](api_services/sumber-urip-ai-service/sentiment_artifacts/metrics.json). Baseline training selesai; lihat bagian 5.6 dan 6.5 untuk bukti dan reproduksi.
- Dense RAG demo, live FS verification, Telegram delivery dan local LLM deployment masih membutuhkan verifikasi. Sentiment serving dan grouped evaluation belum dilakukan. Existing lexical runtime is unchanged.

## 12. Contributors

Divisi AI Engineering — Capstone A26-CS188:

- Arga
- Cornel

Repository ini merupakan dokumentasi bersama pengembangan AI Engineering. Kontribusi individual dapat ditelusuri melalui riwayat commit dan dokumentasi tugas tim.

---

**Sumber Urip AI Microservice** | Asah 2026 Capstone Project
