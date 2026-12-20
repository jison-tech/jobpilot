# JobPilot AI — AI-Powered Job Application Automation Agent

A local, human-in-the-loop **AI Job Application Automation Agent** built to help **2027 graduates and freshers** discover relevant roles, analyze job descriptions against a verified resume, generate fact-checked ATS-friendly tailored PDFs, pre-fill supported application forms, and track progress (including skill gaps and prep notes) in a private **Google Sheet** and local web dashboard.

---

## 1. Problem & Goal

Applying for fresher software and AI roles manually takes hours of repetitive searching, JD reading, resume editing, form filling, and spreadsheet tracking. **JobPilot AI** automates everything *up to* the human approval boundary so you spend ~2 minutes a day reviewing ready-to-submit drafts and learning missing skills instead of doing repetitive clerical work.

### Target Focus
- **Roles:** AI Engineer, Machine Learning Engineer, Python Developer, Frontend Developer (plus entry-level Software Engineer / Intern roles)
- **Experience:** 2027 graduates & freshers (`0–1 YOE`)
- **Locations:** Chennai, Bengaluru (Bangalore), Coimbatore (+ optional India-compatible Remote)

---

## 2. Key Features

- **Compliant Job Discovery:** Fetches jobs from public ATS APIs (**Greenhouse, Lever, Ashby, SmartRecruiters** scoped to `country=in`, **Workable**) plus the **Remotive** public API and optional ATS-only IMAP email alerts. Pre-seeded with 13 verified live boards (`Stripe`, `Databricks`, `Rubrik`, `Cloudflare`, `InMobi`, `Razorpay`, `Groww`, `Meesho`, `Paytm`, `CRED`, `Freshworks`, `Bosch India`, `Sarvam AI`).
- **Restricted Portal Exclusion:** Strictly excludes restricted job portals (`LinkedIn`, `Naukri`, `Indeed`, `Internshala`, `Wellfound`, `Glassdoor`, `Foundit`, `MonsterIndia`, `Instahyre`, `Cutshort`) from automated scraping, email alert parsing, and URL import (HTTP `400`).
- **Two-Layer Deduplication:** Canonical URL normalization (strips tracking params + extracts ATS job IDs), city alias normalization (`Bangalore`→`Bengaluru`, `Madras`→`Chennai`, `CBE`→`Coimbatore`), and fuzzy `(company, normalized_title, location)` matching across **all** statuses (`discovered` through `applied`/`rejected`) to prevent duplicate applications.
- **Deterministic Pre-Filtering:** Drops unrelated roles, senior/staff/lead/manager/SDE 2–3+ roles, high-YOE listings, and country-locked non-India remote postings (`US-Remote`, `Remote, UK/Canada/EU`) before calling the LLM.
- **Verified Master Profile:** Uploads an existing resume (`PDF`, `DOCX`, `TXT`, `MD`), parses it into structured JSON via Gemini (`gemini-3.5-flash-lite`), and requires explicit user review and **Confirm & Lock Master Profile** before tailoring or auto-filling.
- **Gemini JD Analysis:** Scores every JD (`0–100%`) against your Master Profile, returns `eligibility_status`, `matched_skills`, `missing_skills`, `red_flags`, and a concise summary, and auto-shortlists strong eligible matches.
- **Grounded Tailored Resume PDFs:** Selects/rephrases only verified `MasterProfile` facts (no invented skills, metrics, dates, or certifications), runs a **deterministic fact-grounding verifier**, renders a clean single-column A4 ATS PDF via Playwright Chromium, and displays a side-by-side **Master vs. Tailored** diff in the dashboard.
- **Playwright Form Auto-Filler (Embedded Iframe Support):** Runs Chromium in a dedicated Windows-safe worker thread with a persistent profile. Detects hosted and **embedded ATS iframes** (e.g., Greenhouse `job-boards.greenhouse.io/embed/job_app` inside Databricks/Stripe/Rubrik), fills personal/education/link fields, attaches the tailored PDF, flags React autocomplete dropdowns & required checkboxes for human selection, captures a full-page pre-submit screenshot, and **always stops before Submit**.
- **Hard Approval Gate & CAPTCHA Safety:** Server-side `submitter.py` refuses to click Submit without an explicit dashboard confirmation issuing a single-use, constant-time verified `approval_token`. CAPTCHAs, Turnstile, login walls, and OTP/2FA prompts are **never** bypassed — drafts pause immediately as `needs_manual_action`.
- **Autopilot Pipeline & Scheduler:** One-click or recurring scheduled pipeline (`6h / 12h / 24h`) while your PC is on: **Discover → Analyze → Auto-Shortlist → Tailor PDF → Optional Pre-fill → Sync Google Sheet**.
- **Private Google Sheets Tracking:** Syncs via a secret-protected Google Apps Script Web App (`backend/scripts/sheets_webhook.gs`) keeping the sheet **Private ("Only me")**, with transactional SQLite retry outbox. Includes **`Form Status`**, **`Matched Skills`**, **`Missing Skills (To Learn)`**, and **`Prep / AI Summary`** columns plus a live `Summary` tab.
- **Clean React Dashboard:** Six views — **Overview** (KPIs, funnel, Autopilot, sync badge), **Job Pipeline** (`Discovered`, `Shortlisted`, `Applied`, `Interviews`, `Rejected`, `All`), **Approval Queue**, **Master Profile**, **Sources & Boards**, and **Settings**.

---

## 3. System Architecture

```mermaid
flowchart LR
    subgraph Sources["Compliant Sources"]
        ATS["Public ATS APIs\n(Greenhouse / Lever / Ashby\nSmartRecruiters / Workable)"]
        API["Remotive API"]
        URL["Direct URL Paste\n(ATS / Career Pages)"]
    end

    subgraph Backend["FastAPI Backend (Python 3.13)"]
        POL["Domain Policy\n(Blocks Restricted Portals)"]
        DEDUP["Canonicalizer &\nFuzzy Deduplicator"]
        FILT["Hard Filter\n(Role / City / 2027 / YOE)"]
        DB[("SQLite (WAL)\nSource of Truth")]
        GEM["Gemini API\n(gemini-3.5-flash-lite)"]
        TAIL["Resume Tailor +\nFact-Grounding Verifier\n+ Playwright PDF"]
        AP["Autopilot Scheduler\n(6h / 12h / 24h)"]
        PW["Playwright Worker Thread\n(Iframe-Aware Headed Browser)"]
        GATE{"Single-Use Dashboard\nApproval Gate"}
        SYNC["Google Sheets Outbox\n(Apps Script Webhook)"]
    end

    subgraph UI["React + Vite + Tailwind Dashboard"]
        DASH["Overview / Pipeline /\nApproval Queue / Profile /\nSources / Settings"]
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

## 4. Tech Stack

| Layer | Technology |
| --- | --- |
| **Backend API** | Python 3.13, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 |
| **Database** | SQLite (WAL mode, foreign keys, busy timeout) |
| **AI / LLM** | Google `google-genai` SDK (`gemini-3.5-flash-lite` structured JSON outputs) |
| **PDF & Resume Parsing** | `pypdf`, `python-docx`, Jinja2 HTML template, Playwright Chromium PDF |
| **Browser Automation** | Playwright (`sync_api` in dedicated worker thread for Windows stability) |
| **Matching & Dedup** | `rapidfuzz`, regex eligibility/seniority/region filters |
| **Google Sheets Sync** | Private Google Sheet + Apps Script Web App webhook (optional `gspread` fallback) |
| **Frontend Dashboard** | React 18, TypeScript, Vite 6, Tailwind CSS 3, Lucide Icons |
| **Testing** | Pytest (`17` tests covering API, policy, dedup, filtering, grounding, approval gate, sync outbox) |

---

## 5. Project Structure

```text
Automatic Job Apply/
├── .env.local                        # Local secrets (git-ignored)
├── .env.example                      # Template configuration
├── start.bat                         # Windows Command Prompt launcher
├── start.ps1                         # Windows PowerShell launcher
├── README.md                         # Quick setup guide
├── PROJECT_OVERVIEW.md               # This project documentation
├── backend/
│   ├── requirements.txt
│   ├── data/
│   │   ├── seed_companies.json       # 13 verified live India/AI ATS boards
│   │   ├── job_agent.db              # Local SQLite DB (auto-created)
│   │   ├── resumes/                  # Uploaded master & tailored PDFs
│   │   ├── screenshots/              # Pre-submit & confirmation captures
│   │   └── browser_profile/          # Persistent Playwright Chromium profile
│   ├── scripts/
│   │   └── sheets_webhook.gs         # Private Google Sheet Apps Script webhook
│   ├── app/
│   │   ├── main.py                   # FastAPI entry point & lifespan startup
│   │   ├── config.py                 # Pydantic settings loader (.env.local)
│   │   ├── db/                       # database.py, models.py
│   │   ├── schemas/                  # Pydantic DTOs (job, profile, resume, application)
│   │   ├── templates/resume_ats.html # Single-column A4 ATS resume template
│   │   ├── api/                      # jobs, profile, resumes, applications, sources, autopilot, sync, settings
│   │   └── services/
│   │       ├── policy.py             # Domain policy & restricted portal blocker
│   │       ├── dedup.py              # URL canonicalization & fuzzy deduplication
│   │       ├── filtering.py          # Role, city, 2027/YOE & remote region filters
│   │       ├── gemini_client.py      # google-genai wrapper with retry backoff
│   │       ├── resume_parser.py      # Resume -> MasterProfile parser (explicit skill buckets)
│   │       ├── analyzer.py           # JD vs MasterProfile fit & skill-gap scorer
│   │       ├── tailor.py             # Grounded tailor + verifier + PDF renderer
│   │       ├── autopilot.py          # Automated pipeline & recurring scheduler
│   │       ├── sheets_sync.py        # Apps Script / gspread sync + SQLite outbox
│   │       ├── discovery/            # greenhouse, lever, ashby, smartrecruiters, workable, rss_feeds, email_alerts, url_importer, runner
│   │       └── browser/              # session_manager, captcha_detector, submitter, adapters/
│   └── tests/                        # 17 automated pytest tests
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── api/client.ts
        ├── types/index.ts
        ├── components/               # Layout, JobDrawer, ResumeDiffViewer, AddJobModal, StatusBadge
        └── pages/                    # OverviewPage, PipelinePage, ApprovalQueuePage, ProfilePage, SourcesPage, SettingsPage
```

---

## 6. Setup & Usage

### Prerequisites
- Python `3.13+`, Node.js `20+`, and Playwright Chromium (`playwright install chromium`)

### Configuration (`.env.local`)
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL_FAST=gemini-3.5-flash-lite
GEMINI_MODEL_TAILOR=gemini-3.5-flash-lite

SHEET_BACKEND=apps_script
SHEET_WEBHOOK_URL=https://script.google.com/macros/s/YOUR_ID/exec
SHEET_WEBHOOK_SECRET=your_random_secret
```

### Run on Windows
- **Command Prompt / Explorer:** double-click or run `start.bat`
- **PowerShell:** `powershell -ExecutionPolicy Bypass -File .\start.ps1`
- **Dashboard:** `http://localhost:5173`
- **API Docs:** `http://127.0.0.1:8000/docs`

### Google Sheets Columns Synced
`Job ID | Company | Role | Location | Work Mode | Source | Match Score | Eligibility | Status | Form Status | Matched Skills | Missing Skills (To Learn) | Prep / AI Summary | Discovered Date | Applied Date | Resume File | Job URL | Notes | Last Updated`

Plus an auto-maintained **`Summary`** tab with live `COUNTIF` stage totals.

---

## 7. Verification Summary

- **Automated Backend Suite:** `17/17` tests passing (`pytest backend\tests -v`)
- **Frontend Production Build:** `tsc -b && vite build` clean with `0` errors
- **Live Gemini Pipeline Check (`gemini-3.5-flash-lite`):** resume parsing, JD scoring, and grounded tailoring verified end-to-end (`GROUNDED=True`, `WARNINGS=[]`)
- **ATS PDF Rendering:** verified valid A4 PDF generation via Playwright Chromium
- **Embedded Greenhouse Dry-Run (Databricks):** verified iframe detection, auto-fill of text/year/link fields, dropdown flagging, and submit button location without clicking Submit
- **Google Sheets Webhook:** verified live connection (`OK: Synced 0 row(s)` ping)

---

## 8. Limitations & Future Enhancements

- **Local PC recommended:** Cloud/datacenter deployments trigger more anti-bot/CAPTCHA checks and lack a visible window for manual dropdown selection or reCAPTCHA completion.
- **Custom ATS forms:** Greenhouse (including embedded iframes), Lever, and Ashby are well supported; unusual proprietary career pages fall back to a best-effort generic adapter and flag uncertain fields.
- **Possible future additions:** React-Select dropdown auto-selection helpers, cover-letter draft generation, interview prep flashcards generated from `Missing Skills (To Learn)`, and Telegram/email desktop notifications when drafts enter the Approval Queue.
