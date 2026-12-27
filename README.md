# Travel-Multi-Agent-AI — Multi-Agent Travel Planner

A full-stack web application where a team of specialized AI agents collaborates
to produce a detailed, day-wise travel itinerary — shown **live** as agents work,
then exported as PDF.

## 🚀 Live Demo

**[Try it live → travel-multi-agent-ai.vercel.app](https://travel-multi-agent-ai.vercel.app/)**

> **Note**: The backend runs on Render's free tier and may take 30–60 seconds to wake up on first load if it's been inactive — please allow a moment for the initial request.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                  FRONTEND  (React + Tailwind, Vite)             │
│  Login → Trip Form → Live Progress → Results → Saved Trips      │
│  Components: RouteMap (Leaflet), DayCard Poster, JourneyChain   │
│                    ↕ WebSocket (real-time updates)              │
└──────────────────────────┬──────────────────────────────────────┘
                           │ REST + WebSocket
┌──────────────────────────▼──────────────────────────────────────┐
│                    FASTAPI  BACKEND                             │
│   /auth/*   /trips/*   /trips/ws/{id}   /trips/{id}/export-pdf │
│              ↓ BackgroundTask                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              LANGGRAPH  PIPELINE                         │   │
│  │                                                          │   │
│  │  [Parser] ──► [Route Planner] ──► [Train/Bus/Flight]    │   │
│  │                                        │                │   │
│  │                              [Transport Comparison]      │   │
│  │                                        │                │   │
│  │                    [Hotel]  [Local Experience]           │   │
│  │                                        │                │   │
│  │                          [Budget Optimizer]              │   │
│  │                                        │                │   │
│  │                       [Itinerary Compiler] ──► DB       │   │
│  └──────────────────────────────────────────────────────────┘   │
│                          ↕                                     │
│  ┌────────────────────────────────┐ ┌────────────────────────┐  │
│  │  services/browser_fetch.py     │ │ services/image_fetch.py│  │
│  │  - Date-specific cache key     │ │ - Unsplash/Pexels API  │  │
│  │  - Rate-limit per domain       │ │ - Fallback placeholders│  │
│  │  - services/region_config.py   │ └────────────────────────┘  │
│  └────────────────────────────────┘                             │
│               ↕                   ↕                             │
│  ┌──────────────────┐   ┌──────────────────────────┐           │
│  │   SQLite (ORM)   │   │  Groq API (llama-3.3-70b) │           │
│  └──────────────────┘   └──────────────────────────┘           │
└─────────────────────────────────────────────────────────────────┘
```

---

## Quick Start — Single Dev Command (Root Level)

Run both the FastAPI backend and React frontend with a single command from the project root:

```bash
# 1. Install root dependencies (once)
npm install

# 2. Start backend + frontend together
npm run dev
```

`npm run dev` starts:
- 🚀 **Backend** (`uvicorn` on `http://localhost:8000`)
- 💻 **Frontend** (`vite` on `http://localhost:5173`, automatically opens browser)

> **Note**: The backend virtual environment must already be created at `backend/.venv`. If missing, see the Initial Setup section below.

---

## Initial Setup (Cross-Platform: Mac / Linux / Windows)

### 1. Prerequisites
- Python 3.12 (`python3` on Mac/Linux, `python` on Windows)
- Node.js 18+
- A [Groq](https://console.groq.com) API key

---

### 2. Backend Setup

#### 🍎 macOS / 🐧 Linux
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# Create environment config file
cp .env.example .env
```

#### 🪟 Windows (Command Prompt — `cmd.exe`)
```cmd
cd backend
python -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
playwright install chromium

:: Create environment config file
copy .env.example .env
```

#### 🪟 Windows (PowerShell)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium

# Create environment config file
Copy-Item .env.example .env
```

> **Note on Playwright**: The `playwright install chromium` command is identical across all operating systems.

---

### 3. Environment Variables Configuration

Edit `backend/.env` and set your credentials:

- Set `GROQ_API_KEY` to your Groq API key (`gsk_...`).
- Set `JWT_SECRET` to a strong random string.

#### Generating a JWT Secret Key

- **macOS / Linux**:
  ```bash
  python3 -c "import secrets; print(secrets.token_hex(32))"
  ```
- **Windows (Command Prompt / PowerShell)**:
  ```powershell
  python -c "import secrets; print(secrets.token_hex(32))"
  ```

---

### 4. Frontend Setup (All Platforms)

```bash
cd frontend
npm install
```

---

## Useful Utility Commands (Cross-Platform)

### Terminating a Hanging Process on Port 8000

If `http://localhost:8000` is already in use by a background process:

#### 🍎 macOS / 🐧 Linux
```bash
# Find Process ID on port 8000
lsof -i :8000

# Terminate process
kill -9 <PID>
```

#### 🪟 Windows (Command Prompt / PowerShell)
```cmd
:: Find Process ID on port 8000
netstat -ano | findstr :8000

:: Terminate process (replace <PID> with the number from rightmost column)
taskkill /PID <PID> /F
```

---

## Region Configuration Extension Point (`services/region_config.py`)

The application supports global scalability by decoupling scraping targets from agent logic via `services/region_config.py`.

---

## Agent Roster

| Agent | Role |
|---|---|
| **Parser** | Free-text → structured JSON + region/country detection + duration inference + round-trip detection |
| **Route Planner** | Multi-candidate hub resolution, distance calculation, multi-leg routing, fallback via intermediate hub, round-trip return legs |
| **Train Agent** | Hub-to-hub train options with tiered classes (General / Sleeper / 3rd AC) |
| **Bus Agent** | Hub-to-hub + sparse fixed-timing rural bus schedules with tiered classes (Seater / Non-AC Sleeper / AC Sleeper) |
| **Flight Agent** | Flight options (skipped when pref=train/bus) |
| **Transport Comparison** | Scores all combinations, suggests best fit |
| **Hotel Agent** | Accommodation options within budget |
| **Local Experience** | LLM-generated 6–10 activities per trip with `place_type` tags |
| **Budget Optimizer** | Rebalances plan (max 2 loops) or calculates savings suggestion if no budget specified |
| **Itinerary Compiler** | Assembles final structured JSON + destination photos |

---

## Running Tests

### 🍎 macOS / 🐧 Linux
```bash
cd backend
source .venv/bin/activate
pytest tests/ -v
```

### 🪟 Windows
```cmd
cd backend
.venv\Scripts\activate.bat
pytest tests/ -v
```

---

## Environment Variables Reference

| Variable | Required | Default / Example | Description |
|---|---|---|---|
| `GROQ_API_KEY` | ✅ | `gsk_...` | Your Groq API key |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Model name override |
| `JWT_SECRET` | ✅ | `random_secret_hex` | Secret for JWT authentication tokens |
| `JWT_ALGORITHM` | No | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `1440` | Auth token validity duration in minutes |
| `DATABASE_URL` | No | `sqlite+aiosqlite:///./travel_agent.db` | SQLAlchemy connection URL |
| `ALLOWED_ORIGINS` | No | `http://localhost:5173` | Comma-separated CORS allowed origins for production |
| `UNSPLASH_ACCESS_KEY` | No | `your_key` | Optional Unsplash API key for destination photos |
| `PEXELS_API_KEY` | No | `your_key` | Optional Pexels API key for destination photos |
| `BROWSER_VISIBLE` | No | `false` | Set `true` to show Playwright browser window |
| `BROWSER_FETCH_TIMEOUT` | No | `15` | Scraping timeout per target site in seconds |
| `VITE_API_BASE` | Frontend | `https://your-backend.onrender.com` | Base REST API URL for frontend |
| `VITE_WS_HOST` | Frontend | `your-backend.onrender.com` | Host string for frontend WebSocket connections |

---

## Deployment (Render + Vercel)

### Backend Deployment on Render

1. Connect your repository to **Render**.
2. Render will automatically detect `render.yaml` at the project root.
3. Configure the environment variables in the Render Dashboard:
   - `GROQ_API_KEY`: Your production Groq key.
   - `JWT_SECRET`: A secure random string.
   - `ALLOWED_ORIGINS`: Your Vercel frontend URL (e.g. `https://travel-multi-agent-ai.vercel.app`).
4. Build command: `pip install -r requirements.txt && playwright install chromium && playwright install-deps chromium`
5. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### Frontend Deployment on Vercel

1. Import the repository into **Vercel** and set the Root Directory to `frontend`.
2. Configure Environment Variables in Vercel settings:
   - `VITE_API_BASE`: `https://your-backend-name.onrender.com`
   - `VITE_WS_HOST`: `your-backend-name.onrender.com`
3. Vercel automatically detects Vite and `vercel.json` for client-side SPA routing.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI + Python 3.12 |
| Maps & GIS | Leaflet.js + OpenStreetMap + Nominatim Geocoding |
| Image Fetching | Unsplash / Pexels API + Fallback Placeholders |
| Database | SQLite via SQLAlchemy (async) |
| Agent framework | LangGraph |
| LLM | Groq API (llama-3.3-70b-versatile) |
| Browser automation | Playwright (headless Chromium) |
| Frontend | React 18 + Tailwind CSS v3 + Vite |

---

## Phase 2B — International Trip Support

### How It Works

When the Parser Agent detects `origin_country != destination_country`, the pipeline routes through a distinct sub-flow instead of the domestic train/bus logic:

```
[Parser] → [Route Planner] → [International Flight Agent]
                                        ↓
                              [Last-Mile Ground/Domestic Agent]
                                        ↓
                              [Transport Comparison] → [Hotel] → ...
```

### New Agents

| Agent | File | Role |
|---|---|---|
| **International Flight Agent** | `backend/agents/international_flight_agent.py` | Finds 2–4 layover route options (e.g. HYD → AUH → ORD). 15 s timeout safeguard; falls back to mock routes. |
| **Last-Mile Agent** | `backend/agents/last_mile_agent.py` | Evaluates domestic options (flight, rental car, Amtrak, bus) from landing city → true destination. Tiered pricing. |

### Mock Layover Data

Live flight aggregators (Google Flights, Skyscanner) return anti-bot responses in headless browsers, so realistic **mock layover data** is used:

- 3 route options are returned: via Abu Dhabi (`₹65,000`), via Dubai (`₹72,000`), via Frankfurt (`₹78,000`)
- Budget Optimizer automatically swaps to the cheapest route option if over budget
- Each option includes `layovers` list, `stops_count`, `route_summary`, `duration_hours`, and `landing_airport`

### Extending `LAST_MILE_CONFIG`

To add last-mile transport support for a new country, edit `backend/services/region_config.py`:

```python
LAST_MILE_CONFIG: dict[str, list[str]] = {
    ...
    "CANADA": ["rental_car", "via_rail", "bus", "domestic_flight"],  # add your country here
    ...
}
```

Supported transport mode strings: `rental_car`, `amtrak`, `via_rail`, `rail_pass`, `flixbus`, `bus`, `train`, `cab`, `domestic_flight`.

### Frontend — International Journey Chain

The `JourneyChain` component renders 3 distinct segment card types:

| Segment Type | Visual | Controls |
|---|---|---|
| `international_flight` | 🌐 INTL FLIGHT badge, terracotta gradient | `⚙ Switch Route` → inline route selector with airline, summary, duration |
| `domestic_flight` | ✈️ DOMESTIC FLIGHT badge, teal | N/A (auto-assigned from last-mile agent) |
| `ground_transport` | 🚗 GROUND badge | `⚙ Change Tier` / `⬇ Switch to cheaper option` |

The `RouteMap` plots layover airports as intermediate waypoints (🛑 markers) on the flight arc, with an orange dashed polyline overlay for international legs.

### Test with International Query

To test locally:
1. Start backend + frontend (`npm run dev` from project root)
2. Register / log in
3. Submit: **"Trip from Hyderabad to Michigan, 5 days, budget ₹1,00,000, prefer flight"**
4. Observe the pipeline route through International Flight Agent → Last-Mile Agent
5. The Journey Chain should show 3 cards: Intl Flight → Last-Mile Ground/Domestic → (Return legs if round trip)
