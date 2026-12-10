# FindmyPic — Production Architecture & Engineering Roadmap

> Companion to README.md. This document proposes a production system; it does not describe deployed infrastructure. Repository: https://github.com/Harshithsp/FindmyPic

## 1. Goals and baseline

Build a secure, consent-based event photo delivery platform for photographers and guests. Support isolated events, asynchronous ingestion, authorized retrieval, original-quality downloads, auditability and predictable costs. The current local FastAPI prototype uses Google Drive, JSON, InsightFace Buffalo_L and FAISS. Automatic selfie matching, production authorization and SQL integration remain incomplete. Six sample photos and 33 indexed vectors are not an accuracy benchmark. Do not expose the prototype publicly.

## 2. Target architecture

```mermaid
flowchart TD
 A[Photographer portal] --> B[FastAPI on ECS]
 G[Guest portal] --> B
 C[Cognito authentication] --> B
 B --> D[(RDS PostgreSQL)]
 B --> E[Private S3 originals]
 E --> F[S3 event notifications / SQS]
 F --> H[ECS or AWS Batch workers]
 H --> I[Licensed inference provider]
 H --> D
 H --> J[Private S3 previews]
 B --> K[Authorized retrieval provider]
 K --> D
 B --> L[CloudFront signed delivery]
 J --> L
 E --> L
 B --> M[CloudWatch]
 H --> M
```

Use one AWS region initially, selected for residency, latency, availability and price. Consider Mumbai for India-based customers. Keep S3 and databases private. Use IAM roles rather than static access keys. Use separate development, staging and production accounts or environments.

## 3. Amazon S3 migration

- Replace Google Drive-specific calls behind a storage interface: upload, stat, stream, delete, authorized download and preview generation.
- Use private buckets or isolated prefixes for originals, previews and temporary exports. Example keys: `events/{event_uuid}/originals/{photo_uuid}.jpg` and `events/{event_uuid}/previews/{photo_uuid}.webp`.
- Issue short-lived presigned upload URLs after checking event ownership, quota and permitted file type. Validate actual content, dimensions and size server-side; quarantine invalid uploads.
- Use multipart uploads for large files; abort abandoned uploads using lifecycle rules. Enable encryption, Block Public Access and bucket-owner-enforced ownership. Use KMS when required by the threat model.
- Track object keys, checksums, size and processing status in SQL. Do not persist expiring signed URLs. Use SHA-256 or explicit S3 checksum fields for deduplication; multipart ETags are not reliable content hashes.
- Generate small previews asynchronously. Deliver through CloudFront with Origin Access Control and signed URLs/cookies after authorization. Keep original downloads authorized separately.
- Use S3 lifecycle policies for temporary ZIPs, expired events and archival tiers. Align versioning and backup retention with deletion obligations.
- Migrate existing Drive data only with owner authorization. Inventory, copy in bounded batches, verify checksums and counts, reconcile failures, then switch the storage adapter. Keep Drive read-only until acceptance.

## 4. Database: Amazon RDS PostgreSQL

Start with PostgreSQL as the authoritative store. Use SQLAlchemy and Alembic migrations. Store binary images in S3, not SQL. Use UUIDs, UTC timestamps, foreign keys, transactions and connection pooling.

Illustrative metadata schema (not yet implemented):

```sql
CREATE TABLE events (
 id uuid PRIMARY KEY,
 owner_id uuid NOT NULL,
 name text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 expires_at timestamptz
);
CREATE TABLE photos (
 id uuid PRIMARY KEY,
 event_id uuid NOT NULL REFERENCES events(id) ON DELETE CASCADE,
 object_key text NOT NULL UNIQUE,
 preview_key text,
 sha256 text NOT NULL,
 size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
 status text NOT NULL CHECK (status IN ('pending','processing','ready','failed')),
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(event_id, sha256)
);
CREATE INDEX photos_event_status_idx ON photos(event_id,status,created_at,id);
CREATE TABLE event_members (
 event_id uuid REFERENCES events(id) ON DELETE CASCADE,
 user_id uuid NOT NULL,
 role text NOT NULL CHECK (role IN ('owner','staff','guest')),
 PRIMARY KEY(event_id,user_id)
);
CREATE TABLE photo_grants (
 photo_id uuid REFERENCES photos(id) ON DELETE CASCADE,
 user_id uuid NOT NULL,
 expires_at timestamptz,
 PRIMARY KEY(photo_id,user_id)
);
CREATE INDEX photo_grants_user_idx ON photo_grants(user_id,photo_id);
CREATE TABLE processing_jobs (
 id uuid PRIMARY KEY,
 photo_id uuid NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
 pipeline_version text NOT NULL,
 status text NOT NULL,
 attempts integer NOT NULL DEFAULT 0,
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(photo_id,pipeline_version)
);
```

Add consent records, revocation, audit logs, deletion requests and export jobs before production. Enforce tenant/event boundaries in every query and consider row-level security as defense in depth. Use keyset pagination, bounded result sizes, EXPLAIN (ANALYZE, BUFFERS) in staging, slow-query monitoring, pool limits and RDS Proxy if connection churn warrants it. Enable backups and test point-in-time recovery. Multi-AZ is an availability option, not a substitute for backups.

## 5. AI and retrieval infrastructure

The prototype has SCRFD detection, Buffalo_L recognition embeddings (512 dimensions), ONNX Runtime CPU and FAISS IndexFlatIP. Existing weights are research/non-commercial; obtain appropriate commercial rights or replace with a licensed provider before launch. Do not assume open-source code licensing covers model weights or training data.

Define a provider-neutral retrieval interface returning authorized photo IDs, provider version and request status. Require explicit participant consent, scoped event access, revocation and a human review path for uncertain results. Do not expose raw biometric vectors or an unrestricted vector-search API to guests. Review applicable biometric/privacy law and vendor retention policies before choosing a provider. AWS Rekognition is a possible managed service to evaluate subject to these requirements, not an implemented dependency or blanket recommendation.

For generic vector workloads, compare FAISS (local exact baseline), PostgreSQL pgvector (SQL integration), and OpenSearch vector search (distributed search). Evaluate recall against an exact baseline, memory, filtering, build time, updates, cost and tail latency. Choose one only after workload testing; avoid maintaining multiple indexes unnecessarily. Keep provider-specific data isolated and deletable.

Compute choices: ECS CPU workers for modest workloads; EC2 GPU or AWS Batch GPU workers for measured inference bottlenecks; SageMaker endpoints or asynchronous inference when managed model hosting is justified. Benchmark actual supported model/provider and instance types. Never assume GPU is cheaper without measuring throughput and utilization.

## 6. Asynchronous processing and reliability

S3 notifications feed SQS; workers validate inputs, generate previews, invoke approved processing providers and update SQL. SQS standard delivery can duplicate or reorder messages, so make jobs idempotent using photo ID and pipeline version. Configure visibility timeouts, bounded retries, dead-letter queues and alarms. Reconcile missing notifications periodically. Use queue age and depth for autoscaling; cap concurrency to protect databases and budget. Use transactional outbox or reconciliation for SQL/queue consistency. Record per-stage latency and errors without logging images or sensitive vectors.

## 7. API and application contracts

Proposed endpoints: `POST /events`, `POST /events/{id}/uploads`, `GET /events/{id}/jobs`, `GET /events/{id}/photos`, `POST /events/{id}/retrieval`, `GET /retrieval/{request_id}`, `POST /exports`, `GET /exports/{id}`, `DELETE /events/{id}`. All require authenticated, scoped authorization. Return only permitted photos; signed URLs expire. Use pagination, request IDs, structured errors, rate limits and idempotency keys. Long-running operations return HTTP 202 with a job ID. The current `/event/photo`, `/event/results`, `/event/photos`, ZIP and vector endpoints must be secured or removed before deployment. Do not treat knowledge of a photo ID as authorization.

## 8. Performance and quality metrics

Measured local baseline: 33 vectors from 6 photos; 13.31 s processing run (~2.22 s/photo); synthetic FAISS 100,000-vector query ~11.41 ms. These are separate tests, not production SLAs or recognition accuracy. No real retrieval precision/recall or SQL benchmark exists yet.

Measure retrieval quality on a consented, labeled, held-out dataset: photo-level precision = TP/(TP+FP), recall = TP/(TP+FN), F1, precision@K, recall@K, mAP and false-match/non-match rates. Report denominators, confidence intervals and performance across lighting, occlusion and image quality. Separate detection quality from retrieval quality. Prioritize preventing unauthorized disclosure; do not use similarity scores as accuracy percentages.

Initial engineering targets (provisional, not measured): metadata API p95 <300 ms; authorized retrieval API p95 <2 s excluding asynchronous processing and large downloads; preview delivery p95 <1 s on a defined test network; 99.9% monthly availability after production hardening. Track p50/p95/p99, throughput, queue age, job failure rate, database CPU/IOPS/connections, cache hit rate, memory and cost per processed photo. Load-test with synthetic or consented data at 1k, 10k and 100k photos, concurrent guests, cold/warm caches and realistic file sizes. Revise targets based on budget and measurements.

## 9. Capacity and cost model (summary)

Example assumptions: 10,000 photos x 7 MB = 70 GB originals; 150 KB previews = 1.5 GB; 100,000 generic 512-dimensional float32 vectors = 204.8 MB raw (excluding index overhead). A 1 TB event archive needs separate lifecycle and delivery budgeting. At the observed local 2.22 s/photo, 10,000 photos would take ~6.17 hours serially, excluding network and retries; cloud throughput is unmeasured.

Estimate monthly cost = storage GB-month + requests + transfer/CDN + compute hours + database instance/storage/IO + queue + logging + backups + managed inference fees. Downloading originals repeatedly can dominate egress. Use AWS Pricing Calculator for the chosen region and actual usage; no free-production guarantee. Set AWS Budgets alerts, quotas, retention limits and automatic scale-down. Start without Redis, GPU or OpenSearch unless benchmarks justify them.

## 10. Security and privacy launch gates

Cognito/OIDC authentication, role-based event authorization, least-privilege IAM, TLS, encryption at rest, Secrets Manager, private networking, WAF/rate limiting as appropriate, dependency scanning and audit logs. Obtain explicit consent for sensitive processing and provide non-biometric photo delivery alternatives. Define retention and deletion workflows including provider data, indexes, caches and backups. Test cross-event access, ID enumeration, expired links, malicious uploads, oversized images, ZIP abuse and revoked access. Never commit credentials, photos, embeddings or production identifiers. Review legal obligations and commercial model rights with qualified professionals. Do not launch until these gates pass.

## 11. Deployment and operations

Package FastAPI and workers as separate Docker images. Push to ECR using GitHub Actions with AWS OIDC (no long-lived AWS keys). Use Terraform for VPC, IAM, S3, RDS, SQS, ECS, CloudFront and alarms. Run database migrations as a controlled deployment task. Deploy staging first, run tests, then promote immutable images. Use health checks, rolling deployment and rollback procedures. CloudWatch dashboards and alarms cover errors, latency, queue backlog, storage and spend. Define incident response, backup restoration drills, RPO/RTO and on-call ownership. Use an ALB for API ingress and ACM certificates for TLS.

## 12. Implementation roadmap

- [ ] P0: audit current code, remove unrestricted gallery/vector endpoints, establish consent and authorization design, verify model/provider license.
- [ ] P0: create storage abstraction and S3 adapter; private upload/download flow; migration and checksum tests.
- [ ] P0: introduce PostgreSQL metadata, migrations, event isolation and authorization tests.
- [ ] P1: implement SQS workers, preview pipeline, retries and idempotency.
- [ ] P1: integrate an approved retrieval provider through the scoped API contract; validate quality and privacy on consented test data.
- [ ] P1: asynchronous ZIP exports to S3, expiry and access controls.
- [ ] P1: Docker, Terraform, staging deployment, CI/CD, monitoring and cost alarms.
- [ ] P2: benchmark and optimize compute, SQL, CDN and generic vector workloads; add cache or distributed search only if needed.
- [ ] P2: load testing, disaster recovery, security review, retention/deletion verification and production acceptance.

## 13. Developer handover

Clone `https://github.com/Harshithsp/FindmyPic.git`. Read README.md first. Keep the local prototype working while implementing production adapters in a separate branch. Suggested modules: `src/storage/`, `src/db/`, `src/jobs/`, `src/providers/`, `src/auth/`, `migrations/`, `infra/`, `tests/`. These paths are proposals, not existing files. Use mock storage and synthetic data for CI. Each PR should include tests, migration/rollback instructions, security implications and measured performance where relevant. Do not deploy public endpoints until authorization and privacy controls pass. No AWS resources have been created by this document.

## 14. Official references

- S3: https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html
- RDS PostgreSQL: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html
- ECS: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html
- SQS: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html
- AWS Pricing Calculator: https://calculator.aws/
- PostgreSQL: https://www.postgresql.org/docs/
- pgvector: https://github.com/pgvector/pgvector
- Terraform AWS provider: https://registry.terraform.io/providers/hashicorp/aws/latest/docs



## 15. Detailed capacity planning and hardware sizing (revision 2)

All GB/TB figures below are decimal. GiB = 2^30 bytes. These are planning scenarios, not AWS quotes or measured production benchmarks. The local prototype measured 13.31 seconds for six photos (2.22 s/photo), and 18.22 seconds in a separate metadata run. Neither measures end-to-end recognition quality. The sample is too small for a reliable throughput forecast. No cloud inference, SQL, concurrency or power measurements exist yet.

### 15.1 Object storage budget

Assume 7 MB original, 0.15 MB thumbnail, 0.50 MB preview. Keep originals immutable; generate derivatives independently. Headroom is a budget allowance, not preallocated S3 capacity.

| Photos | Originals GB | Thumbnails GB | Previews GB | Total GB | Total +20% GB |
|---:|---:|---:|---:|---:|---:|
| 1,000 | 7.00 | 0.15 | 0.50 | 7.65 | 9.18 |
| 10,000 | 70.00 | 1.50 | 5.00 | 76.50 | 91.80 |
| 50,000 | 350.00 | 7.50 | 25.00 | 382.50 | 459.00 |
| 100,000 | 700.00 | 15.00 | 50.00 | 765.00 | 918.00 |
| 1,000,000 | 7,000.00 | 150.00 | 500.00 | 7,650.00 | 9,180.00 |

A 1 TB original archive contains approximately 142,857 photos at 7 MB each. Derivatives add approximately 92.9 GB; with 20% headroom the budget becomes 1.31 TB, excluding backups and exports. For 100,000 photos, a full second copy of originals adds 700 GB. S3 versioning, cross-region replication, incomplete multipart uploads and archived objects can increase billed bytes. Model retention by monthly cohorts: monthly ingested GB × retained months, plus derivatives and versions. S3 has no need to reserve a fixed disk size.

### 15.2 Database and generic vector storage

Illustrative metadata allocation: 2 KiB/photo for rows and indexes, excluding audit, jobs, grants and database bloat. Generic float32 vector payload = dimensions × 4 bytes; at 512 dimensions this is 2,048 bytes. The table uses an independent generic workload of five vectors per photo-equivalent solely to budget storage; it is not a recognition configuration. Actual index overhead depends on engine and settings. Reserve 2–3× raw vector bytes as an initial test budget for index and working copies, then measure. Do not expose sensitive vectors through public APIs.

| Photo-equivalents | Metadata MiB | Generic vectors | Raw vector MiB | 3× budget MiB |
|---:|---:|---:|---:|---:|
| 1,000 | 2.0 | 5,000 | 9.8 | 29.3 |
| 10,000 | 19.5 | 50,000 | 97.7 | 293.0 |
| 50,000 | 97.7 | 250,000 | 488.3 | 1,464.8 |
| 100,000 | 195.3 | 500,000 | 976.6 | 2,929.7 |
| 1,000,000 | 1,953.1 | 5,000,000 | 9,765.6 | 29,296.9 |

PostgreSQL initial storage: 20–50 GiB for pilot, 100–200 GiB for larger deployments as a planning starting point; scale based on measured table/index size, WAL, backups and free space. Grants can dominate metadata: one million grant rows at an assumed 200 bytes/row including indexes adds ~200 MB before bloat. Audit volume = events/day × bytes/event × retention days. Keep at least 25% operational free space as an initial policy. Monitor pg_total_relation_size, pg_stat_statements, cache hit rate, WAL generation, IOPS, CPU and connection saturation. Separate backup storage and temporary query space. Never store original JPEGs in SQL.

### 15.3 Compute and memory starting points

These are candidate test configurations for image decoding, preview generation, API and authorized provider integration, not guaranteed recognition capacity. Provider-specific inference sizing must come from licensed vendor documentation and measured load tests. Do not assume a GPU is necessary.

| Service | Pilot | Growing deployment | Scale-out option |
|---|---|---|---|
| FastAPI | 1–2 vCPU, 2–4 GiB/task | 2–4 vCPU, 4–8 GiB/task | Multiple stateless ECS tasks |
| Image processing workers | 4 vCPU, 8–16 GiB | 8 vCPU, 16–32 GiB | Queue-driven worker pool |
| PostgreSQL | 2 vCPU, 4–8 GiB | 4 vCPU, 16 GiB | 8+ vCPU, 32+ GiB; replicas only if measured need |
| Generic search service | 2–4 vCPU, 8 GiB | 4–8 vCPU, 16–32 GiB | Partitioned service after testing |
| Optional licensed GPU provider | Vendor-approved configuration | Benchmark supported 16–24 GiB GPU class if required | Autoscale against vendor throughput and queue SLO |
| Worker temporary disk | 20–50 GiB | 50–100 GiB | Bounded scratch; stream from S3 |

A 6000×4000 RGB uint8 image occupies 72 MB decoded (about 68.7 MiB); float32 RGB occupies 288 MB. Multiple decode/resize buffers increase peak RSS. Four concurrent decodes alone may use 288 MB of raw uint8 buffers. Measure peak RSS per worker, runtime/model resident memory and native allocator overhead; avoid loading multiple model copies in API processes. Size RAM = OS + runtime + resident models + concurrent job peak + cache/index + 25–30% headroom. Use bounded queues and enforce image pixel limits. GPU VRAM depends on licensed model, input shapes, batch, precision and runtime; obtain measured peak allocation before selecting hardware. GPU utilization, memory, host-to-device transfer and CPU decode can each bottleneck a pipeline.

### 15.4 Processing time and throughput

The following table extrapolates the observed local *photo processing* run of 2.22 s/photo, assuming serial processing, unchanged workload and no additional network or retry overhead. It is not a production recognition benchmark. For cloud sizing, measure each stage independently and use measured aggregate throughput.

| Photos | Serial extrapolation hours | Required throughput for 1-hour ingestion (photos/s) | For 8-hour ingestion (photos/s) |
|---:|---:|---:|---:|
| 1,000 | 0.62 | 0.28 | 0.03 |
| 10,000 | 6.17 | 2.78 | 0.35 |
| 50,000 | 30.83 | 13.89 | 1.74 |
| 100,000 | 61.67 | 27.78 | 3.47 |
| 1,000,000 | 616.67 | 277.78 | 34.72 |

Measure upload, queue wait, decode, preview generation, approved provider latency, SQL commit and delivery separately. Worker count for a generic job pipeline = ceil(arrival rate / measured sustainable jobs per worker per second), with headroom for bursts and failures. This assumes independent workers; shared CPU, network and database limits invalidate linear scaling. Benchmark 1, 2, 4 and 8 workers using non-sensitive test images; stop increasing concurrency when throughput flattens or latency/errors increase. Use SQS queue age to scale; drain backlog before scaling down. For recognition, request the approved provider's measured latency, throughput quotas, accuracy report, hardware requirements and pricing; validate independently with authorized evaluation data. No recognition speed or accuracy is guaranteed by the prototype.

### 15.5 Network and delivery

| Transfer | Ideal time at 100 Mbps | Ideal time at 1 Gbps |
|---|---:|---:|
| 7 MB original | 0.56 s | 0.056 s |
| 70 GB event | 1.56 h | 9.33 min |
| 700 GB event | 15.56 h | 1.56 h |
| 1 TB archive | 22.22 h | 2.22 h |

Formula: seconds = bytes × 8 / bits per second. Real transfers are slower; at 70% link efficiency multiply by 1.43. Upload bandwidth may be lower than download. A 100-guest burst, each viewing 30 thumbnails of 150 KB, transfers 450 MB; if completed in 10 seconds it requires 360 Mbps aggregate delivery. If each downloads 20 originals, total egress is 14 GB. Use CDN, lazy loading, pagination and asynchronous exports. Track origin and CDN bytes separately. Use short-lived authorized links and prevent cross-event caching leaks.

### 15.6 SQL and API performance budget

Initial SLO candidates (not measured): SQL indexed metadata lookup p95 20–50 ms; metadata API p95 300 ms; authorized retrieval API p95 2 seconds excluding asynchronous jobs and downloads; 99.9% availability after hardening. Define load profile: 10, 50, 100 and 500 concurrent sessions, with measured request rate and realistic think time. Concurrency is not requests per second. Example 100 users making one request every 5 seconds = 20 RPS average. At 0.3 s mean response time, Little's Law gives 6 average in-flight requests; bursts and tail latency need additional capacity. Set connection pools per task so total connections remain below database limits with reserve for maintenance. Example 4 tasks × 10 connections = 40 application connections. Benchmark with pgbench for database primitives and k6/Locust for authenticated APIs using synthetic fixtures. Capture p50/p95/p99, error rates, rows scanned, CPU, RAM, IOPS and lock waits. Test cold and warm caches, pagination, bulk inserts, deletes and restore. No SQL throughput has been measured yet.

### 15.7 Power and energy

Electrical watts are distinct from CPU/GPU capacity. Cloud customers normally pay instance-hours, not measured watts. Local energy (kWh) = average measured wall watts / 1000 × hours. Example scenarios, not hardware specifications:

| Average wall draw | 8-hour job | 24-hour operation | 30 days always on |
|---:|---:|---:|---:|
| 40 W laptop | 0.32 kWh | 0.96 kWh | 28.8 kWh |
| 150 W CPU server | 1.2 kWh | 3.6 kWh | 108 kWh |
| 350 W GPU workstation | 2.8 kWh | 8.4 kWh | 252 kWh |
| 600 W GPU server | 4.8 kWh | 14.4 kWh | 432 kWh |

At an illustrative ₹8/kWh, the 350 W workstation costs ₹22.40 for an eight-hour job, excluding cooling and other costs. Measure actual wall draw with a power meter; GPU TDP is not system consumption. For owned servers, include UPS, cooling, idle draw and network. Data-center PUE multiplies IT energy for facility overhead where applicable. Compare cost per successful processed photo and per authorized delivery rather than watts alone.

### 15.8 AWS monthly cost worksheet

Use Mumbai or the chosen region in AWS Pricing Calculator. Do not assume free tier or current prices. Fill in current rates for S3 storage class, requests, CloudFront delivery, EC2/ECS, RDS, SQS, KMS, NAT, logs, backups and provider fees. Illustrative workload: 10,000 new photos/month, three months retention, 76.5 GB per cohort, 229.5 GB steady-state originals and derivatives, 100 GB delivery/month, 730 hours/month for each always-on component. One original plus two derivatives implies at least 30,000 object writes per cohort, before retries and multipart requests. Example compute budget: two API tasks × 730 hours = 1,460 task-hours; 40 worker-hours/month is a placeholder, not a measured requirement. RDS 730 instance-hours plus storage and backups. Total = sum(quantity × regional unit rate) + taxes and currency conversion. Include NAT hourly/data fees or evaluate private endpoints, ALB, minimum managed-service charges, cross-AZ transfer, and retrieval/early-deletion charges for archival classes. Use AWS Budgets and tag costs by environment/event. Set spend alerts; alerts do not automatically stop charges. Never promise zero-cost production.

### 15.9 Quality, security and acceptance gates

Use the metric definitions in section 8. Record a consented held-out evaluation dataset size, ground truth, uncertainty and subgroup/quality breakdowns; do not report a similarity score as accuracy. Obtain approved provider documentation for recognition capability, licensing, retention, deletion and independent evaluation. Test authorized retrieval and access revocation, cross-event isolation, audit coverage, export expiry and deletion across SQL, S3, provider, caches and backups. No public deployment until authorization and privacy tests pass. Current automatic matching is incomplete. For generic search, measure recall@K against an exact baseline with synthetic vectors, p95 latency, memory and build/update time. Keep these measurements distinct from biometric evaluation.

### 15.10 Engineering handover and measurement deliverables

- [ ] Inventory actual photo sizes, retention, upload/download traffic and peak sessions.
- [ ] Record per-stage timing, CPU utilization, peak RSS, disk and network metrics on staging.
- [ ] Obtain approved recognition provider capacity and quality evidence; document legal and commercial rights.
- [ ] Produce SQL EXPLAIN plans, load-test reports and database storage measurements.
- [ ] Produce regional AWS calculator estimate with assumptions and date.
- [ ] Run security, deletion and recovery tests; set RPO/RTO based on business requirements.
- [ ] Commit only code, synthetic fixtures and sanitized benchmark reports; never real photos, credentials or biometric indexes.
- [ ] Update this document with measured results before selecting final production hardware.

This revision expands capacity planning; no AWS resources were provisioned, no cloud benchmarks were run, and no automatic matching code was added.
