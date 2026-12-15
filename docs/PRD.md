# Product Requirements Document (PRD): KinoBody LLM — Longevity Video Claim Verifier

**Status:** Draft v1.0  
**Repository:** `KinoBody_LLM`  
**Target Stack:** Next.js (Frontend) · FastAPI (Backend) · Rust `candle` Whisper (Local Fallback) · Gemini 2.5 Flash (LLM)

---

## 1. Problem Statement & Vision

Health, fitness, and longevity content on YouTube and social media frequently cites scientific studies—but viewers have no fast way to tell whether a claim is backed by strong human clinical trials or extrapolated from an underpowered mouse study. Common issues include:
- Presenting **correlation** from observational cohorts as **proven causation**.
- Highlighting dramatic **Relative Risk** (*"40% lower mortality"*) while omitting tiny **Absolute Risk Reduction**.
- Treating **surrogate biomarkers** (e.g., transient blood NAD+ or epigenetic clocks) as **hard longevity outcomes** (lifespan, disease incidence).
- Citing a single unreplicated or underpowered study without showing raw data or conflicting trials.

**Vision:** Build an interactive web dashboard where users paste any longevity/health video URL, automatically extract timestamped claims, cross-check them against live biomedical literature, and inspect a clear, clickable **7-Category Scientific Evidence Scorecard** synchronized with the video player.

---

## 2. Target Users

1. **Health & Longevity Enthusiasts:** Want a fast trust check before buying a supplement or adopting a protocol recommended in a video.
2. **Coaches, Clinicians & Content Reviewers:** Need quick access to the exact underlying PubMed/ClinicalTrials.gov papers and study limitations behind viral health claims.

---

## 3. Core User Journey

1. **Submit Video:** User pastes a YouTube (or supported video) URL into the dashboard.
2. **Live Progress:** User sees real-time pipeline status (*Fetching metadata → Transcribing → Extracting claims → Searching longevity studies → Grading 7 categories*).
3. **Browse Library:** Analyzed videos appear as rich preview cards showing thumbnail, title, channel, overall **Evidence Score**, and claim verdict distribution.
4. **Inspect & Play:** Clicking a video card opens the split-pane **Video & Claim Inspector**:
   - Play the embedded video directly in the dashboard.
   - See color-coded claim markers on the video timeline.
   - Click any timestamped claim to seek the video to that exact moment and inspect its **7-Category Scorecard** and clickable source study links.

---

## 4. Functional Requirements

### 4.1 Video Ingestion & Transcription
- **FR-1:** Accept a video URL (MVP: YouTube URLs; Phase 2: TikTok, Instagram Reels, Podcasts, local uploads).
- **FR-2:** Extract video metadata (title, channel, duration, thumbnail, publish date, embeddable ID).
- **FR-3:** Retrieve timestamped transcripts using a 2-tier strategy:
  - **Primary (0 local RAM):** Fetch existing YouTube captions (`youtube-transcript-api`).
  - **Fallback (Local Rust):** Download audio via `yt-dlp` and transcribe locally with a pure-Rust **Hugging Face `candle`** Whisper (`large-v3-turbo` quantized) binary using Apple Metal GPU acceleration.

### 4.2 Atomic Claim Extraction
- **FR-4:** Filter out intros, ads, sponsorships, and subjective opinions; extract only verifiable health/longevity claims.
- **FR-5:** Each claim must include `claim_text`, verbatim `exact_quote`, `start_sec`, `end_sec`, `intervention`, `outcome`, and any `cited_study_hint` mentioned by the speaker.

### 4.3 Live Scientific Literature Grounding
- **FR-6:** Cross-check each claim against live biomedical APIs (**PubMed / Europe PMC**, **Semantic Scholar**, **OpenAlex**, and **ClinicalTrials.gov**) rather than relying on LLM memory.
- **FR-7:** Every displayed study citation must link to a real, verified identifier (`PMID`, `DOI`, or `NCT` trial ID).

### 4.4 The 7-Category Evidence Evaluation Rubric
Every extracted claim must be evaluated across all 7 categories with a structured status badge, concise explanation, and linked evidence:

| # | Category | Core Question Answered | Expected Output |
| :-: | :--- | :--- | :--- |
| **1** | **Evidence Ladder** | Where do the supporting studies sit in the hierarchy of evidence? | Tier (`Meta-Analysis` → `Human RCT` → `Observational Cohort` → `Case-Control` → `Animal/Mouse` → `In Vitro/Cell` → `Anecdote/None`) |
| **2** | **Linked or Proven to Cause?** | Is this correlation or proven causation? Does the video overstate it? | Verdict (`Proven Causal` · `Strong Observational` · `Correlation Only` · `Mechanistic`) + Confounder & Overstatement flag |
| **3** | **Relative or Absolute Risk?** | Did the video report absolute risk/NNT, or hype a relative risk %? | Framing (`Absolute Shown` · `Relative Only` · `N/A — Continuous Metric`) + extracted Relative & Absolute figures |
| **4** | **Big Enough to Find Anything?** | Was the study statistically powered with adequate sample size & duration? | Power rating (`Well-Powered` · `Moderate` · `Underpowered/Pilot` · `Not Reported`) + `n` and follow-up duration |
| **5** | **Marker or Real Outcome?** | Did the study measure a real clinical outcome or a surrogate biomarker? | Outcome type (`Hard Clinical Outcome` · `Validated Surrogate` · `Unvalidated Biomarker`) + endpoint name |
| **6** | **Repeated by Others?** | Have independent teams replicated the finding, or is it a one-off? | Replication status (`Replicated/Consensus` · `Mixed/Conflicting` · `Single Unreplicated` · `Failed to Replicate`) + citation context |
| **7** | **Raw Data Shown?** | Did the video cite/show real data, and is the study's data open/verifiable? | Two-part check: Video transparency (specific study cited / charts shown) + Study openness (open-access full text / posted trial results) |

### 4.5 Scoring & Separation of Concerns
- **FR-8:** Separate **Study Evidence Strength** (how strong the science is) from **Creator Framing Accuracy** (whether the video accurately represented that science).
- **FR-9:** Compute a transparent **0–100 Evidence Score** and verdict badge (`Strongly Supported`, `Promising / Early`, `Overstated`, `Weak / Unsubstantiated`, `Contradicted`) per claim and aggregated at the video level.

### 4.6 Dashboard & Interactive UI
- **FR-10 (Library View):** Searchable, filterable grid of analyzed videos with thumbnail previews, scores, and claim breakdown pills.
- **FR-11 (Inspector View):** Embedded video player, interactive claim timeline bar, click-to-seek timestamps, expandable 7-category scorecards, and direct source links.

---

## 5. Non-Functional Requirements

- **Hardware Budget:** Must run smoothly during local development (including local Whisper fallback) on a **MacBook Pro M2 with 8GB unified RAM**.
- **Zero-Cost MVP:** Must operate on **\$0 API spend** during MVP development using Google AI Studio's **Gemini 2.5 Flash Free Tier**, free biomedical APIs, and local SQLite + Rust transcription.
- **No Hallucinated Citations:** The grading prompt must strictly ground responses in retrieved API abstracts/metadata; if no matching study is found, the system must explicitly state `No peer-reviewed evidence found`.
- **Responsiveness:** Real-time SSE progress updates so users never stare at a frozen spinner during 30–120s analyses.

---

## 6. Phased Delivery Scope

- **Phase 1 (MVP):** YouTube URLs, `youtube-transcript-api` + Rust `candle` Whisper fallback, Gemini 2.5 Flash claim extraction & 7-category grading, PubMed + Semantic Scholar + OpenAlex retrieval, SQLite persistence, Next.js Library & Split-Pane Video Inspector.
- **Phase 2 (Depth & Multimodal):** ClinicalTrials.gov & Europe PMC full-text parsing, Gemini keyframe visual inspection (to check on-screen charts/axes for Category #7), TikTok/Reels/Podcast support.
- **Phase 3 (Scale):** PostgreSQL + `pgvector` semantic caching of claims/studies, Celery + Redis worker queue, user accounts, and creator-level accuracy leaderboards.

---

## 7. Out of Scope for MVP
- User authentication / multi-tenant billing.
- Live-stream real-time fact checking.
- Medical advice or personalized supplement recommendations (UI must include an educational/informational disclaimer).
