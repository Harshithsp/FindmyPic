# FindmyPic

**AI-powered event photo retrieval | Local CPU prototype | Developer handover**

Repository: https://github.com/Harshithsp/FindmyPic

> Status: working ingestion, detection, embedding extraction, indexing, upload and photo delivery prototype. End-to-end selfie-based retrieval is incomplete. Not production-ready.

## 1. Objective

Provide consenting event participants with a convenient way to retrieve and download their photographs without manually browsing thousands of images. Photographers supply event photographs through Google Drive or local storage. The initial development budget is ₹0, using local compute and existing hardware. Free hosting, storage and commercial model rights are not guaranteed.

## 2. Architecture

```mermaid
flowchart TD
 A[Google Drive / local photos] --> B[Event catalogue and deduplication]
 B --> C[Detection and embedding extraction]
 C --> D[FAISS index + JSON metadata]
 E[Guest camera or upload] --> F[Selfie validation]
 F --> G[Search provider integration - pending]
 D -.-> G
 G --> H[Authorized photo retrieval - authorization pending]
 H --> I[Gallery and downloads]
 B -.-> J[SQLite metadata - proposed]
```

Current storage is local files and JSON; SQL is not implemented. InsightFace Evaluation Studio is optional and separate from the website.

## 3. Technology and models

| Component | Selection | Status |
|---|---|---|
| Language | Python 3.12.10 | Tested locally |
| Backend | FastAPI + Uvicorn | Working |
| Frontend | HTML/CSS/JavaScript, browser camera | Working prototype |
| Detection | SCRFD-10GF, `det_10g.onnx`, 640×640 input | Working |
| Recognition representation | InsightFace Buffalo_L, ResNet50 ArcFace `w600k_r50.onnx`, 112×112 aligned input, 512-dimensional embedding | Extraction tested |
| Runtime | ONNX Runtime CPUExecutionProvider | Working |
| Vector storage | FAISS IndexFlatIP, normalized float32 vectors | Working |
| Image processing | OpenCV, Pillow, NumPy | Working |
| Remote storage | Google Drive API v3, OAuth desktop client, read-only scope | Sample tested |
| Relational metadata | SQLite initially; PostgreSQL optional later | Proposed |

InsightFace SDK 2.1 was installed successfully in the original environment. Use `requirements.txt` for the captured dependencies. Model weights are not in Git. The Buffalo_L pretrained weights are research/non-commercial; verify applicable terms and obtain appropriate rights before commercial use. SDK code licensing and model weight licensing are distinct.

References: [InsightFace](https://github.com/deepinsight/insightface), [FAISS](https://github.com/facebookresearch/faiss/wiki), [FastAPI](https://fastapi.tiangolo.com/), [SQLite](https://sqlite.org/docs.html), [Drive API](https://developers.google.com/drive/api/guides/about-sdk).

## 4. Repository layout

```text
FindmyPic/
  app.py                     # FastAPI application
  build_event_index.py       # Detection metadata generation
  build_face_index.py        # Local vector index generation
  process_event.py           # Event processing test
  requirements.txt
  src/
    drive_auth.py            # OAuth authentication
    face_detector.py         # Custom ONNX detection
    photo_index.py           # Photo catalogue, SHA-256 deduplication
    recognition.py           # InsightFace SDK wrapper
    search_engine.py         # Generic FAISS wrapper
  templates/
    index.html               # Camera/upload interface
    gallery.html             # Gallery and downloads
  test_*.py                  # Component smoke tests
```

Runtime-only directories: `models/`, `data/`, `config/`, `outputs/`, `venv/`. Never commit their contents. The public repository does not supply the original event dataset, OAuth credentials or saved vector index.

## 5. Clone and run (Windows CMD)

```cmd
git clone https://github.com/Harshithsp/FindmyPic.git
cd FindmyPic
py -3.12 -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
mkdir models\buffalo_l
mkdir data\events\ember2026
mkdir data\indexes
mkdir data\cache
mkdir data\selfies
mkdir config
mkdir outputs
```

Obtain the authorized model files separately from the official InsightFace distribution. Place `det_10g.onnx` and `w600k_r50.onnx` in `models/buffalo_l/`. The original Buffalo_L archive also contained `1k3d68.onnx`, `2d106det.onnx`, and `genderage.onnx`; the application recognition wrapper requests detection and recognition only. Do not redistribute the weights without permission.

Use a small, independently consented local test dataset. The original prototype used event key `ember2026`; make this configurable in a later refactor. The application currently loads saved index files at startup, so a fresh clone is not immediately runnable without local assets. Inspect `src/photo_index.py` for its catalogue entry point and generate the catalogue before running `build_face_index.py`. Expected runtime files are `data/indexes/ember2026_photos.json`, `ember2026_faces.faiss`, and `ember2026_face_metadata.json`.

```cmd
python -m uvicorn app:app --host 127.0.0.1 --port 8002 --reload
```

Homepage: http://127.0.0.1:8002 ; Swagger: http://127.0.0.1:8002/docs ; health: http://127.0.0.1:8002/event/health . Keep the server local. Do not expose the prototype through a public tunnel.

### Google Drive setup (optional for local testing)

Create your own Google Cloud project, enable Drive API, configure OAuth consent and a desktop OAuth client. Save its credentials locally as `config/credentials.json`. Run `python src/drive_auth.py` to authenticate if using the existing script entry point. The generated `config/token.json` is private. Use a dedicated account with only authorized event data; testing-mode refresh tokens may expire. The Drive tests accept a folder ID; use your own authorized folder, not the original developer's private folder. Local testing does not require Drive access.

## 6. Existing API contract

| Method | Route | Purpose / limitation |
|---|---|---|
| GET | `/` | Camera/upload UI |
| GET | `/legacy` | Older UI; remove after migration |
| POST | `/upload-selfie` | Multipart upload, single-face validation; no matching |
| GET | `/event/health` | Model/index readiness |
| GET | `/event/photos` | Lists local sample photos; currently unauthenticated |
| GET | `/event/photo/{filename}` | Local photo delivery; path checks, no guest authorization |
| GET | `/event/search?photo_id=...` | Exact catalogue ID lookup, not semantic search |
| POST | `/event/results` | Resolves supplied photo IDs to gallery entries |
| POST | `/event/vector-search` | Generic vector-search prototype; disable public access |
| POST | `/event/match` | Placeholder upload validation; matching not implemented |
| GET | `/gallery` | Gallery UI |
| POST | `/event/download-zip` | Selected filenames; current limits 50 photos / 200 MiB |

Route list reflects the local development history; verify the checked-out `app.py` before relying on it. Existing result contract contains `status`, `event`, `total_results`, and `photos` with `photo_id`, `filename`, and `url`. The frontend helper `displaySearchResults(photoIds)` is intended to consume results from a search provider. A successful health response is not proof of working end-to-end retrieval. Remove unauthenticated photo and vector access before any deployment.

## 7. Measured baseline (developer's local runs)

Hardware: HP ZBook Firefly 15 G8, Intel Core i5-1135G7 (4 cores / 8 threads), 16 GB RAM, Intel Iris Xe; CPU inference. Timings are individual development runs, not controlled benchmarks.

| Measurement | Observed | Interpretation |
|---|---:|---|
| Local sample catalogue | 6 photos | 6000×4000 originals |
| Indexed faces | 33 | 33 metadata records, 512 dimensions |
| Per-photo face counts | 9, 10, 1, 4, 7, 2 | Detection outputs, not ground truth |
| Event processing | 13.31 s / 6 photos | About 2.22 s/photo |
| Detection metadata run | 18.22 s / 6 photos | About 3.04 s/photo |
| Earlier detector-only test | 0.428 s/photo | Different 3-photo sample |
| Earlier embedding-only test | 0.076 s/face | 21 crops, not full pipeline |
| FAISS synthetic 100k vectors | 11.414 ms query | Random vectors, not recognition benchmark |
| FAISS synthetic build | 0.088 s | In-memory synthetic test |
| Saved-index self-query | 1.0 similarity | Sanity check only |
| Drive folder inventory | 3,157 images, ~21.29 GiB | Inventory only, not indexed |
| Drive sample download | 36.29 MiB / 13.06 s | ~2.78 MiB/s |
| Drive thumbnail test | 220×147, 6–14 KB | ~0.49–0.8 s/request |
| Selfie validation | ~0.17–0.19 s | Detection only |

No verified precision, recall, F1, false-match rate or end-to-end retrieval latency is available. Do not report detector confidence or a cosine score as recognition accuracy.

## 8. Retrieval evaluation plan

Use a separately consented, labeled evaluation set with known relevant photographs. Split evaluation data from development data and include difficult lighting, blur, occlusion, group images and no-result cases. Report sample counts and uncertainty. Evaluate only an authorized provider in a controlled environment.

| Metric | Definition |
|---|---|
| Precision | TP / (TP + FP): fraction of returned photos that are relevant |
| Recall | TP / (TP + FN): fraction of relevant photos retrieved |
| F1 | 2 × precision × recall / (precision + recall) |
| Precision@K | Relevant items among first K results / K |
| Recall@K | Relevant items among first K / all relevant items |
| mAP | Mean average precision across queries |
| False match / non-match rates | Incorrect acceptance / rejection rates under a defined evaluation protocol |
| Latency | p50, p95, p99 wall-clock request duration |
| Throughput | Images processed per second and requests per second |
| Resource use | Peak RSS, CPU utilization, disk use, network transfer |

Illustrative engineering goals, not measured results: p95 metadata lookup below 50 ms on local SSD; p95 warm end-to-end request below 3 seconds for a small event, excluding remote downloads; zero unauthorized photo deliveries in access-control tests. Accuracy acceptance criteria must be agreed before deployment, with particular emphasis on preventing disclosure of unrelated photographs. Six images are insufficient to establish production accuracy.

## 9. SQL and storage design (proposed, not implemented)

SQLite is appropriate for a single-machine prototype. Use SQL for metadata, event membership, permissions and job state; keep vector storage separate. PostgreSQL is an option when multiple workers or concurrent writers justify it.

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
CREATE TABLE events (
  event_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE photos (
  photo_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES events(event_id),
  sha256 TEXT NOT NULL,
  storage_ref TEXT NOT NULL,
  width INTEGER, height INTEGER, size_bytes INTEGER,
  UNIQUE(event_id, sha256)
);
CREATE INDEX idx_photos_event ON photos(event_id, photo_id);
CREATE TABLE ingestion_jobs (
  job_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES events(event_id),
  status TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_jobs_event_status ON ingestion_jobs(event_id, status);
CREATE TABLE guest_sessions (
  session_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL REFERENCES events(event_id),
  expires_at TEXT NOT NULL
);
CREATE TABLE photo_grants (
  session_id TEXT NOT NULL REFERENCES guest_sessions(session_id) ON DELETE CASCADE,
  photo_id TEXT NOT NULL REFERENCES photos(photo_id) ON DELETE CASCADE,
  PRIMARY KEY(session_id, photo_id)
);
```

Enforce event membership and session expiry on every delivery operation; use server-issued, authorized grants, not client-provided filenames as authorization. Use parameterized SQL, transactions, batched ingestion, pagination and `EXPLAIN QUERY PLAN`. Store no raw selfie or embedding in SQL by default. Add migration scripts, backups, deletion and retention policies. WAL improves reader/writer coexistence but SQLite still has a single writer. Measure p95 lookup latency, write throughput, lock contention and DB size on representative workloads; no SQL performance has been measured yet.

## 10. Compute and scalability

Raw float32 vector storage is 512 × 4 = 2,048 bytes/vector. At 33 vectors this is 66 KiB; at 100,000 vectors ~195.3 MiB; at 1 million ~1.91 GiB, excluding index overhead and metadata. IndexFlatIP is exhaustive and query cost grows with vector count. Benchmark alternatives only if measured latency requires it. Avoid loading all original photographs into RAM. A decoded 6000×4000 RGB image alone uses ~68.7 MiB before temporary buffers.

At the observed 2.22–3.04 seconds/photo, 3,157 photos would take roughly 1.9–2.7 hours of serial processing, excluding download and retries; this is a rough extrapolation from six images, not a benchmark. At the observed Drive transfer rate, 21.29 GiB would take roughly 2.2 hours of serial transfer under similar conditions. Network and processing may overlap; actual times vary substantially. Use bounded queues, incremental processing, resumable jobs, content hashes and controlled CPU concurrency. Stream ZIP files or use bounded temporary storage instead of unbounded in-memory archives. Benchmark before buying hardware or changing models.

## 11. Pending work and priorities

- [ ] P0: Review current source and remove duplicate routes, stale backups and placeholder behavior.
- [ ] P0: Define consent, event access, retention and deletion requirements; review model rights.
- [ ] P0: Complete the authorized search-provider integration; the current `/event/match` route is a placeholder, not a working recognition endpoint.
- [ ] P0: Connect authorized results to the existing gallery and downloads; prevent cross-event access and arbitrary filename requests.
- [ ] P0: Validate using a small consented dataset and independently labeled ground truth.
- [ ] P1: Introduce SQLite migrations and transactional event metadata; version index and metadata together.
- [ ] P1: Add configurable event IDs, startup checks, safe error handling and upload pixel limits.
- [ ] P1: Implement incremental Drive ingestion, retry/backoff, cache cleanup and thumbnail delivery.
- [ ] P1: Add unit/integration tests, performance reporting and security tests.
- [ ] P2: Improve UI, accessibility, mobile experience and deployment strategy after functional validation.

## 12. Developer handover (friend / coding assistant)

Clone the repository and read `app.py`, `src/`, `templates/` and the test scripts. Treat the repository as an incomplete prototype. Do not assume local runtime assets are included. Reuse existing components where appropriate, and make small reviewable commits. Work on a feature branch; document changes, dependencies, test results and unresolved issues. Keep all private data local and use only authorized, consented test material. Do not expose a public gallery or unrestricted search endpoint. Do not claim that a health check, self-vector lookup or detection confidence proves retrieval accuracy. Prefer a reproducible six-photo smoke test before scaling up. Any production provider must satisfy privacy, consent, authorization and licensing requirements.

```cmd
git checkout -b feature/developer-handover
```

## 13. Security and licensing

Never commit OAuth tokens, credentials, model weights, private Drive identifiers, event photos, selfies or biometric indexes. Review Git history and rotate any exposed secrets. Require HTTPS, authenticated event access, server-side authorization, rate limiting, upload validation, minimal retention, deletion controls and audit logging before deployment. Avoid logging sensitive payloads. The public repository has no confirmed project license; public visibility alone does not grant unrestricted reuse rights. Obtain permission for third-party code, datasets and models. Do not publish company-owned materials without authorization.

## 14. Contribution and status

Maintainer: Harshithsp. Open a pull request for changes. The current project is a local proof of concept, not a deployed service. No paid services are required for the existing local smoke tests; production costs and licensing remain unresolved.
