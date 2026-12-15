# Software Architecture Document: KinoBody LLM

**Version:** 1.0  
**Target Environment:** Local-first on Apple Silicon M2 (8GB RAM), Cloud-ready (Docker / Postgres)

---

## 1. High-Level Architecture

The system follows a clean **3-component local-first architecture** designed to stay lightweight on an 8GB M2 MacBook Pro while remaining trivially deployable to production:

1. **Next.js Frontend (`frontend/`):** App Router UI with embedded video player, timeline claim scrubber, and 7-category scorecards.
2. **FastAPI Backend (`backend/`):** Async orchestrator for ingestion, LLM structured extraction/grading, live scientific API retrieval, and SSE progress streaming.
3. **Pure-Rust Transcription CLI (`transcriber/`):** Lightweight Rust binary built on **Hugging Face `candle`** with **Apple Metal** GPU acceleration (zero C++ dependencies), invoked on demand only when a video lacks YouTube captions.

```mermaid
flowchart TD
    subgraph Client["Frontend (Next.js App Router)"]
        UI["Video Library & Split-Pane Inspector"]
        Player["YouTube IFrame / Video Player"]
        SSEClient["SSE Progress Listener"]
    end

    subgraph API["Backend (FastAPI - Python 3.11+)"]
        Router["REST & SSE Endpoints"]
        Orchestrator["Async Pipeline Worker"]
        Ingest["Ingestion Service\n(yt-dlp + YT Transcript API)"]
        Extractor["Claim Extractor\n(Gemini 2.5 Flash + Pydantic)"]
        Retriever["Literature Retriever\n(Async httpx Fan-Out)"]
        Grader["7-Category Grader\n(Gemini 2.5 Flash + Rubric Schema)"]
    end

    subgraph RustWorker["Local Fallback (Pure Rust)"]
        Candle["candle-whisper CLI\n(whisper-large-v3-turbo q4 + Metal)"]
    end

    subgraph External["External Free APIs"]
        Gemini["Google AI Studio\n(Gemini 2.5 Flash)"]
        PubMed["PubMed / Europe PMC"]
        S2["Semantic Scholar & OpenAlex"]
        CT["ClinicalTrials.gov v2"]
    end

    DB[("SQLite (MVP) -> PostgreSQL + pgvector")]

    UI -->|"POST /api/videos"| Router
    SSEClient <-->|"GET /api/jobs/:id/events"| Router
    Router --> Orchestrator
    Orchestrator --> Ingest
    Ingest -.->|"Only if no captions"| Candle
    Orchestrator --> Extractor
    Extractor <--> Gemini
    Orchestrator --> Retriever
    Retriever <--> PubMed
    Retriever <--> S2
    Retriever <--> CT
    Orchestrator --> Grader
    Grader <--> Gemini
    Orchestrator --> DB
    Router --> DB
```

---

## 2. Technology Choices & Rationale

| Component | Choice | Why |
| :--- | :--- | :--- |
| **Frontend** | Next.js 15 (App Router), TypeScript, Tailwind CSS, `shadcn/ui` | Fast interactive UI, typed API layer, clean split-pane video player state, rich scorecard components. |
| **Backend** | FastAPI, Python 3.11+, `httpx` (async), Pydantic v2 | First-class async I/O for parallel PubMed/OpenAlex/Semantic Scholar calls, native SSE, and strict Pydantic structured outputs for the 7-category rubric. |
| **Local Transcriber** | Pure Rust (`candle-core`, `candle-nn`, `candle-transformers` with `metal` feature) | Native Apple Silicon Metal GPU acceleration with **no C++ toolchain**, ~0.8–1.2 GB peak RAM with quantized `whisper-large-v3-turbo`, runs as an isolated subprocess so memory is 100% freed when transcription finishes. |
| **LLM** | Google Gemini 2.5 Flash (`google-genai` SDK) | Generous free tier via Google AI Studio, strong structured JSON output, large context window for long transcripts, and future-ready multimodal support for video frames. |
| **Database** | SQLite (`aiosqlite` + SQLAlchemy 2.0 async) → PostgreSQL + `pgvector` | Zero-setup MVP with zero background RAM overhead; changing `DATABASE_URL` upgrades cleanly to Postgres later. |

---

## 3. End-to-End Request Sequence

```mermaid
sequenceDiagram
    actor User
    participant Next as Next.js UI
    participant API as FastAPI
    participant Worker as Async Pipeline
    participant Sci as PubMed / S2 / OpenAlex
    participant LLM as Gemini 2.5 Flash
    participant DB as SQLite / Postgres

    User->>Next: Paste Video URL & Click Analyze
    Next->>API: POST /api/videos { url }
    API->>DB: Insert Video (status=queued) & Job
    API-->>Next: 202 Accepted { video_id, job_id }
    Next->>API: GET /api/jobs/{job_id}/events (SSE)

    Worker->>Worker: Stage 1: yt-dlp metadata + YT Transcript (or Rust candle fallback)
    Worker-->>Next: SSE: "Transcript ready (14m 20s)"

    Worker->>LLM: Stage 2: Extract timestamped longevity claims (Pydantic schema)
    LLM-->>Worker: Claims[] (with timestamps & study hints)
    Worker-->>Next: SSE: "Extracted 6 checkable claims"

    loop For each Claim (bounded concurrency)
        Worker->>Sci: Stage 3: Parallel search (PubMed, Semantic Scholar, OpenAlex)
        Sci-->>Worker: Candidate studies (abstracts, PMIDs, DOIs, citations)
        Worker->>LLM: Stage 4: Grade claim vs. studies on 7 categories
        LLM-->>Worker: Structured 7-Category Scorecard + Score
        Worker->>DB: Persist Claim, Studies & ClaimStudies
        Worker-->>Next: SSE: "Graded claim i / N"
    end

    Worker->>DB: Update Video (status=completed, overall_score)
    Worker-->>Next: SSE: "Completed"
    Next->>API: GET /api/videos/{video_id}
    API-->>Next: Full Video + Claims + 7-Category Scorecards
```

---

## 4. Data Model

```mermaid
erDiagram
    VIDEOS ||--o{ CLAIMS : contains
    VIDEOS ||--o{ JOBS : tracks
    CLAIMS ||--o{ CLAIM_STUDIES : references
    STUDIES ||--o{ CLAIM_STUDIES : cited_in

    VIDEOS {
        uuid id PK
        string url
        string platform
        string external_id
        string title
        string channel
        string thumbnail_url
        int duration_sec
        string status
        float overall_score
        datetime created_at
    }

    JOBS {
        uuid id PK
        uuid video_id FK
        string status
        string current_stage
        int progress_pct
        string error_message
        datetime updated_at
    }

    CLAIMS {
        uuid id PK
        uuid video_id FK
        int start_sec
        int end_sec
        text claim_text
        text exact_quote
        string intervention
        string outcome
        string verdict
        float evidence_score
        float creator_accuracy_score
        json rubric_7_categories
    }

    STUDIES {
        uuid id PK
        string pmid
        string doi
        string nct_id
        string title
        string authors
        int year
        string journal
        string study_type
        int sample_size
        int citation_count
        text abstract
        string url
    }

    CLAIM_STUDIES {
        uuid claim_id FK
        uuid study_id FK
        string relationship
        float relevance_score
    }
```

### Structured 7-Category JSON Schema (`claims.rubric_7_categories`)

```json
{
  "evidence_ladder": {
    "tier": "human_rct",
    "score": 85,
    "summary": "Supported by 2 small human randomized controlled trials."
  },
  "causality": {
    "status": "correlation_only",
    "overstated_by_video": true,
    "confounder_risk": "high",
    "summary": "Video claims sauna causes 40% lower mortality, but cited study is observational (healthy-user bias)."
  },
  "risk_framing": {
    "type": "relative_only_misleading",
    "relative_metric": "40% lower all-cause mortality",
    "absolute_metric": "Not disclosed in video",
    "nnt": null,
    "summary": "Only relative risk reduction was quoted; absolute risk reduction was omitted."
  },
  "statistical_power": {
    "rating": "well_powered",
    "sample_size_n": 2315,
    "duration": "20.7 years median follow-up",
    "summary": "Large cohort with long follow-up, though limited to middle-aged Finnish men."
  },
  "outcome_type": {
    "classification": "hard_clinical_outcome",
    "measured_endpoint": "All-cause mortality & sudden cardiac death",
    "summary": "Measures real clinical endpoints rather than a surrogate biomarker."
  },
  "replication": {
    "status": "mixed_or_limited",
    "citation_count": 480,
    "summary": "Consistent with other Finnish cohort follow-ups, but lacks large independent human RCTs."
  },
  "raw_data_transparency": {
    "video_cites_specific_study": true,
    "video_shows_data": false,
    "study_open_access": true,
    "summary": "Video named the 2015 JAMA study but showed no confidence intervals or raw rates; full paper is open access."
  }
}
```

---

## 5. REST & SSE API Contract

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/videos` | Submit a video URL; returns `{ video_id, job_id }` and starts async pipeline. |
| `GET` | `/api/videos` | List analyzed videos (supports `?search=`, `?min_score=`, `?sort=`). |
| `GET` | `/api/videos/{video_id}` | Fetch full video metadata, claims, 7-category rubrics, and linked studies. |
| `DELETE` | `/api/videos/{video_id}` | Delete a video and its associated claims/jobs. |
| `GET` | `/api/jobs/{job_id}/events` | Server-Sent Events (SSE) stream emitting real-time stage & progress updates. |
| `GET` | `/api/health` | Health check (verifies DB, Gemini key presence, and Rust transcriber binary availability). |

---

## 6. Memory Budget for MacBook Pro M2 (8GB RAM)

Running everything locally requires keeping steady-state RAM low:
- **Next.js Dev Server:** ~450–650 MB
- **FastAPI + SQLite (`aiosqlite`):** ~120–180 MB
- **Primary YouTube Ingestion (`youtube-transcript-api`):** ~20 MB (0 ML model RAM)
- **Fallback Rust `candle` Whisper (`large-v3-turbo` q4 on Metal):** ~0.9–1.2 GB **only while transcribing** — because it runs as a short-lived CLI subprocess, macOS immediately reclaims 100% of its unified memory as soon as the transcript JSON is returned.

**Total steady-state dev footprint:** **< 1 GB RAM** (leaving plenty of headroom for macOS + browser + IDE).

---

## 7. Planned Monorepo Directory Structure

```text
KinoBody_LLM/
├── docs/
│   ├── PRD.md                   # Product Requirements Document
│   └── ARCHITECTURE.md          # Software Architecture Document
├── backend/                     # FastAPI (Python 3.11+)
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py            # Env settings (GEMINI_API_KEY, DATABASE_URL, etc.)
│   │   ├── db.py                # Async SQLAlchemy setup
│   │   ├── models/              # ORM models & Pydantic schemas
│   │   ├── api/                 # /videos, /jobs (SSE), /health
│   │   └── services/
│   │       ├── ingestion.py     # yt-dlp + youtube-transcript-api + Rust CLI bridge
│   │       ├── extractor.py     # Gemini timestamped claim extraction
│   │       ├── literature.py    # PubMed, Europe PMC, Semantic Scholar, OpenAlex
│   │       ├── grader.py        # 7-Category rubric evaluator
│   │       └── pipeline.py      # Async job orchestrator + SSE event bus
│   ├── pyproject.toml
│   └── .env.example
├── transcriber/                 # Pure-Rust CLI (Hugging Face candle + Metal)
│   ├── Cargo.toml
│   └── src/main.rs              # Audio -> timestamped JSON via whisper-large-v3-turbo
└── frontend/                    # Next.js (App Router + TypeScript + Tailwind)
    ├── src/
    │   ├── app/
    │   │   ├── page.tsx         # Video Library + URL Submission Bar
    │   │   └── videos/[id]/page.tsx # Split-Pane Player + 7-Category Inspector
    │   ├── components/
    │   │   ├── VideoCard.tsx
    │   │   ├── ClaimTimeline.tsx
    │   │   └── Scorecard7.tsx
    │   └── lib/api.ts
    └── package.json
```

---

## 8. Key Engineering Guardrails

1. **Free-Tier Rate Limiting (Gemini & Science APIs):**
   - Use an `asyncio.Semaphore(2)` when grading claims concurrently so we stay cleanly within Gemini Free Tier RPM limits and PubMed's 3 req/sec (10 req/sec with free NCBI API key) limit.
   - Add exponential backoff (`tenacity`) on HTTP 429 responses.
2. **Citation Integrity:**
   - The grader receives retrieved study objects with assigned `study_id`s and must return only IDs from that list—preventing invented PMIDs or DOIs.
3. **Graceful Degradation:**
   - If Semantic Scholar rate-limits, continue using PubMed + OpenAlex results rather than failing the whole job.
