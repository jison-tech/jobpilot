# JobPilot AI

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=0f172a)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-Chromium-2EAD33?logo=playwright&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-slate)

A local, **human-in-the-loop AI Job Application Automation Agent** built for **2027 graduates and freshers (0–1 YOE)** targeting **AI Engineer**, **ML Engineer**, **Python Developer**, and **Frontend Developer** roles in **Chennai, Bengaluru, and Coimbatore** (+ India-compatible Remote).

JobPilot AI automates the repetitive ~90% — **discovering jobs, filtering, deduplicating, analyzing JDs, generating fact-checked tailored PDF resumes, pre-filling supported ATS forms, and syncing everything to a private Google Sheet** — while keeping a **strict human approval gate** before any application is submitted.

---

## Features

- **Compliant Discovery:** Scans public ATS APIs (**Greenhouse, Lever, Ashby, SmartRecruiters** scoped to India, **Workable**), the **Remotive** public API, optional ATS-only IMAP email alerts, and direct career-page URLs. Pre-seeded with 13 live boards (`Stripe`, `Databricks`, `Rubrik`, `Cloudflare`, `InMobi`, `Razorpay`, `Groww`, `Meesho`, `Paytm`, `CRED`, `Freshworks`, `Bosch India`, `Sarvam AI`).
- **Restricted Portal Exclusion:** Blocks restricted job boards (`LinkedIn`, `Naukri`, `Indeed`, `Internshala`, `Wellfound`, `Glassdoor`, etc.) from scraping, email alert parsing, and URL import.
- **Duplicate Prevention:** Canonicalizes URLs, extracts ATS job IDs, normalizes city aliases (`Bangalore` → `Bengaluru`, `Madras` → `Chennai`, `CBE` → `Coimbatore`), and runs fuzzy matching across **all** pipeline statuses.
- **Deterministic Filtering:** Drops unrelated roles, senior/staff/lead/manager/SDE 2–3+ postings, high-YOE requirements, and country-locked non-India remote jobs before calling the LLM.
- **Verified Master Profile:** Parses an uploaded resume (`PDF`, `DOCX`, `TXT`, `MD`) into structured JSON with Gemini (`gemini-3.5-flash-lite`) and requires manual confirmation & locking before tailoring or auto-filling.
- **JD Analysis & Skill-Gap Insights:** Scores every JD (`0–100%`) against your Master Profile with matched skills, **missing skills to learn**, eligibility, red flags, and a concise summary.
- **Zero-Fabrication Tailored PDFs:** Selects and rephrases *only verified Master Profile facts*, runs a deterministic grounding verifier checking every ID, skill, metric, certification, and achievement, renders a clean single-column A4 ATS PDF via Playwright Chromium, and displays a side-by-side diff.
- **Iframe-Aware Playwright Auto-Filler:** Runs Chromium in a Windows-safe worker thread, handles embedded ATS iframes (e.g., Greenhouse embeds inside Databricks/Stripe/Rubrik), flags React autocomplete dropdowns for review, captures full-page screenshots, and **always stops before Submit**.
- **Autopilot Scheduler:** Optional recurring pipeline (`6h / 12h / 24h`) while your PC is on: **Discover → Analyze → Auto-Shortlist → Tailor PDF → Optional Pre-fill → Sync Sheet**.
- **Private Google Sheets Tracking:** Syncs via a secret-protected Apps Script Web App webhook (`backend/scripts/sheets_webhook.gs`) with a transactional SQLite retry outbox.
- **Clean Dashboard:** Manage **Discovered**, **Shortlisted**, **Applied**, **Interviews**, and **Rejected** jobs, plus an **Approval Queue**, **Master Profile**, **Sources & Boards**, and **Settings**.

---

## Architecture

```mermaid
flowchart LR
    subgraph Sources["Compliant Sources"]
        ATS["Public ATS APIs\n(Greenhouse / Lever / Ashby\nSmartRecruiters / Workable)"]
        API["Remotive API"]
        URL["Direct Career URL"]
    end

    subgraph Backend["FastAPI Backend (Python 3.13)"]
        POL["Domain Policy\n(Excludes Restricted Portals)"]
        DEDUP["URL Canonicalizer &\nFuzzy Deduplicator"]
        FILT["Role / City / 2027\nEligibility Filter"]
        DB[("SQLite (WAL)\nSource of Truth")]
        GEM["Gemini API\n(gemini-3.5-flash-lite)"]
        TAIL["Resume Tailor +\nFact-Grounding Verifier\n+ Playwright PDF"]
        AP["Autopilot Scheduler\n(6h / 12h / 24h)"]
        PW["Playwright Worker Thread\n(Iframe-Aware Browser)"]
        GATE{"Single-Use Dashboard\nApproval Gate"}
        SYNC["Google Sheets Outbox\n(Apps Script Webhook)"]
    end

    subgraph UI["React + Vite + Tailwind Dashboard"]
        DASH["Overview / Pipeline / Approval Queue\nMaster Profile / Sources / Settings"]
    end

    ATS --> POL
    API --> POL
    URL --> POL
    POL --> DEDUP --> FILT --> DB
    AP --> POL
    AP --> GEM
    AP --> TAIL
    AP --> PW
    DB <--> GEM
    DB <--> TAIL
    PW --> DASH
    DASH -->|"Approve & Submit"| GATE --> PW
    DB --> SYNC --> GS["Private Google Sheet\n(Applications + Summary)"]
    DASH <-->|"REST API"| Backend
```

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Backend API** | Python 3.13, FastAPI, Uvicorn, Pydantic v2 (`pydantic-settings`), SQLAlchemy 2.0 |
| **Database** | SQLite (WAL mode, foreign keys, busy timeout) |
| **AI / LLM** | Google `google-genai` SDK (`gemini-3.5-flash-lite`) |
| **Automation & PDF** | Playwright (`sync_api`), `pypdf`, `python-docx`, Jinja2 |
| **Filtering & Dedup** | `httpx`, `beautifulsoup4`, `rapidfuzz` |
| **Frontend** | React 18, TypeScript, Vite 6, Tailwind CSS 3, `lucide-react` |
| **Tracking** | Private Google Sheet + Apps Script Web App webhook (optional `gspread`) |
| **CI & Quality** | GitHub Actions, Ruff, TypeScript (`tsc -b`), structured rotating logs |

---

## Quick Start

### Prerequisites
- **Python 3.13+**
- **Node.js 20+** and **npm**
- A **Google Gemini API key** (from Google AI Studio)

### 1. Configure environment variables
Copy `.env.example` to `.env.local` in the project root and add your key:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL_FAST=gemini-3.5-flash-lite
GEMINI_MODEL_TAILOR=gemini-3.5-flash-lite
```

### 2. Install dependencies
```powershell
# Backend
cd backend
pip install -r requirements.txt
playwright install chromium

# Frontend
cd ..\frontend
npm install
```

### 3. Run the app
From the project root:
- **Windows Command Prompt / File Explorer:** `start.bat`
- **PowerShell:** `powershell -ExecutionPolicy Bypass -File .\start.ps1`

Open:
- **Dashboard:** http://localhost:5173
- **API Docs:** http://127.0.0.1:8000/docs

### 4. First-run workflow
1. Go to **Master Profile** → upload your resume → review the parsed JSON → click **Confirm & Lock Master Profile**.
2. Go to **Sources & Boards** → click **Run Discovery Now** (or **Overview → Run Autopilot Now**).
3. Review **Job Pipeline** → inspect match scores, skill gaps, and side-by-side tailored resume diffs.
4. Click **Fill Form (For Approval)** on supported ATS jobs → inspect screenshot & fields in **Approval Queue** → check the confirmation box → click **Approve & Submit** (or **Discard**).

---

## Private Google Sheets Setup (Optional, ~2 min)

Keep your Google Sheet **Private ("Only me")** — public edit links cannot accept anonymous API writes and expose personal data.

1. Open your Google Sheet → **Extensions → Apps Script** → paste [`backend/scripts/sheets_webhook.gs`](backend/scripts/sheets_webhook.gs) and save (`Ctrl + S`).
2. Open **Project Settings (gear icon) → Script Properties** → add:
   - **Property:** `WEBHOOK_SECRET`
   - **Value:** a long random string
3. Click **Deploy → New deployment → Web app** (*Execute as:* **Me**, *Who has access:* **Anyone**) → authorize and copy the Web App URL.
4. Add these lines to `.env.local` and restart the backend:
   ```env
   SHEET_BACKEND=apps_script
   SHEET_WEBHOOK_URL=https://script.google.com/macros/s/YOUR_DEPLOYED_ID/exec
   SHEET_WEBHOOK_SECRET=your_exact_WEBHOOK_SECRET_value
   ```
5. Open **Settings** → click **Test Webhook** → click **Push All Jobs to Sheet**.

### Synced Columns
`Job ID | Company | Role | Location | Work Mode | Source | Match Score | Eligibility | Status | Form Status | Matched Skills | Missing Skills (To Learn) | Prep / AI Summary | Discovered Date | Applied Date | Resume File | Job URL | Notes | Last Updated`

Plus an auto-maintained **`Summary`** tab with live `COUNTIF` totals per pipeline stage.

---

## Safety & Compliance Guarantees

- **No fabricated qualifications:** Tailored resumes only reference verified `MasterProfile` IDs and must pass `verify_grounding()`.
- **No silent auto-submit:** Submitting requires an explicit dashboard confirmation that issues a single-use, constant-time verified `approval_token` (`hmac.compare_digest`).
- **No CAPTCHA / login bypass:** reCAPTCHA, hCaptcha, Turnstile, login walls, and 2FA pause immediately as `needs_manual_action` for manual completion.
- **No restricted-portal scraping:** `LinkedIn`, `Naukri`, `Indeed`, `Internshala`, `Wellfound`, `Glassdoor`, etc. are blocked across discovery, email alerts, and URL import.
- **Local-first privacy:** Secrets (`.env.local`), SQLite DB, uploaded resumes, screenshots, logs, and browser sessions stay strictly local and git-ignored.

---

## Contributing & Branch Workflow

- `main` — production releases
- `develop` — integration branch
- `feat/*`, `fix/*`, `chore/*` — feature branches merged into `develop` via Pull Request

Before opening a PR:
```powershell
python -m compileall -q backend/app
ruff check backend/app --config backend/pyproject.toml
npm --prefix frontend run build
```

See [`PROJECT_OVERVIEW.md`](PROJECT_OVERVIEW.md) for extended design notes and [`AGENTS.md`](AGENTS.md) for AI coding agent instructions.

---

## License

Released under the [MIT License](LICENSE).
