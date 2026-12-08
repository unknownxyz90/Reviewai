# ReviewAI — Restaurant Customer Review Generator 🚀

**ReviewAI** is a mobile-first, AI-powered customer review assistant designed for restaurants and cafes (currently tailored for **Cafe TFC & Restro**, Rajpur). 

Customers scan a QR code at their table or billing counter, enter a few brief notes about their experience, select a star rating, and ReviewAI instantly generates **30 grounded, authentic review drafts** (100–120 words each) using Groq LLMs. The customer taps their favorite draft, clicks **Copy & Open Platform**, and is redirected straight to Google Reviews, Justdial, or Instagram with their review copied to the clipboard.

---

## ✨ Features

- 📱 **Mobile-Optimized UX**:
  - Touch-friendly layout with 48px+ tap targets.
  - 16px input font size to eliminate annoying iOS Safari auto-zooming.
  - Horizontal swipeable cards for effortless draft browsing on mobile screens.
  - Subtle haptic feedback (`navigator.vibrate`) on touch-enabled devices.
- 🎯 **Grounded & Anti-Hallucination**:
  - Strict prompting constraints: Never invents food items, staff names, or experiences not mentioned in the customer's visit notes.
  - Automatic `needs_more_details` prompt when notes are too sparse for long-form reviews.
- ⚡ **High-Concurrency Backend**:
  - Non-blocking `AsyncGroq` client for simultaneous mobile users.
  - Sliding-window in-memory **Rate Limiting** to protect Groq API quota from scrapers and bots.
  - CORS configuration with configurable allowed origins.
- 🐳 **Production-Ready**:
  - `Dockerfile` & `docker-compose.yml` included for one-command containerized deployment.
  - Healthcheck endpoints (`/health`).

---

## 🏗️ Architecture

```text
Resturant Startup/
├── index.html                 # Mobile-first interactive single-page app
├── main.py                    # FastAPI async backend + Groq client
├── Dockerfile                 # Container build definition
├── docker-compose.yml         # Container orchestration
├── requirements.txt           # Python dependencies
├── .env.example               # Environment variables template
├── tests/
│   └── test_generation_model.py # Comprehensive unit & mock tests
└── docs/                      # Architectural specs & design plans
```

---

## 🚀 Quickstart Guide

### 1. Prerequisites
- Python 3.10+ installed
- Groq Cloud API Key ([Get one free at Groq Console](https://console.groq.com/keys))

### 2. Setup Virtual Environment & Install Dependencies
```bash
# Clone the repository and enter the directory
cd "Resturant Startup"

# Create a virtual environment
python -m venv .venv

# Activate the virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Variables
Create a `.env` file from `.env.example`:
```bash
cp .env.example .env
```
Open `.env` and set your `GROQ_API_KEY`:
```env
GROQ_API_KEY=gsk_your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
MAX_TOKENS=8192
TEMPERATURE=0.8
ALLOWED_ORIGINS=*
RATE_LIMIT_PER_MINUTE=25
```

### 4. Run the Development Server
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
Open [http://localhost:8000](http://localhost:8000) on your desktop or mobile browser.

---

## 🐳 Run with Docker

To run the entire stack inside a Docker container:
```bash
docker compose up -d --build
```
Your service will be live at `http://localhost:8000`.

---

## 🧪 Running Unit Tests

Run the test suite using Python's standard `unittest` framework:
```bash
python -m unittest discover -s tests -v
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the mobile-friendly web UI |
| `GET` | `/health` | Healthcheck endpoint (`{"status": "ok"}`) |
| `POST` | `/generate-reviews` | Generates 30 review drafts from customer experience notes |

---

## 📄 License
Private & Proprietary — Developed for Cafe TFC & Restro.
