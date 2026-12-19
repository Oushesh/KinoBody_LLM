# KinoBody LLM — Longevity Video Claim Verifier

Paste any longevity or health video URL to transcribe claims, cross-check them against live peer-reviewed studies (**PubMed**, **OpenAlex**, **Semantic Scholar**), and inspect a **7-Category Scientific Evidence Scorecard** synchronized with an interactive video player.

## Architecture
- **`backend/`** — FastAPI (Python 3.12), async SQLite (`aiosqlite`), `youtube-transcript-api`, `yt-dlp`, Gemini 2.5 Flash structured outputs, and SSE live progress streaming.
- **`frontend/`** — Next.js 15 (App Router, TypeScript, Tailwind CSS) with Video Preview Library, Split-Pane YouTube Player, interactive claim timeline, and 7-category scorecards.
- **`transcriber/`** — Pure-Rust CLI using **Hugging Face `candle`** with Apple Metal GPU acceleration (zero C++), invoked as an isolated subprocess fallback when a video lacks YouTube captions.

See [docs/PRD.md](docs/PRD.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full design.

## Quick Start (MacBook Pro M2 / Local Dev)

### 1. Backend (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Edit backend/.env and paste your free GEMINI_API_KEY from https://aistudio.google.com
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000).

### 3. Optional: Build Pure-Rust `candle` Transcriber Fallback (Apple Metal)
Only needed for videos without YouTube captions (or non-YouTube URLs):
```bash
cd transcriber
cargo build --release --features metal
```

### 4. Run Backend Tests
```bash
cd backend
pytest
```


## References:
   <How to test the videos from the link given> https://www.youtube.com/watch?v=xxkX88fZDRY
