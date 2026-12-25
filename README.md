# LTIC Intern Management Platform

A full-stack intern management, task tracking, messaging, and **AI-powered project recommendation** platform built with **FastAPI**, **Streamlit**, **SQLite**, **scikit-learn**, and **Docker**.

---

## Features

- **Role-Based Authentication & Authorization:** Custom PBKDF2-HMAC-SHA256 password hashing and HS256 JWT tokens supporting `admin`, `mentor`, and `intern` roles.
- **Intern Dossier Management:** Create and update intern profiles, CVs, skills, and status (`active`, `completed`, `paused`).
- **Task Tracking & Mentor Feedback:** Mentors assign tasks with due dates (`todo`, `in_progress`, `completed`) and provide feedback; interns track and update their progress.
- **Content-Based Project Recommendations:** Uses **TF-IDF vectorization** and **Cosine Similarity** (`scikit-learn`) to match intern skills against available mentor projects and rank top recommendations.
- **Direct Messaging:** Built-in messaging between interns, mentors, and admins with conversation summaries and read status.
- **Analytics Dashboard:** Platform-wide overview endpoint (`/analytics/overview`) and interactive Streamlit views.
- **Dockerized Deployment:** Ready-to-run `docker-compose.yml` separating the FastAPI backend and Streamlit frontend.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend API** | FastAPI, Uvicorn, Pydantic |
| **Frontend UI** | Streamlit, Requests, Pandas |
| **Database** | SQLite (`ltic.db`, `schema.sql`) |
| **ML / Recommendations** | scikit-learn (`TfidfVectorizer`, `cosine_similarity`) |
| **Containerization** | Docker & Docker Compose |

---

## Project Structure

```text
ltic3dsp/
├── main.py                 # FastAPI backend, JWT auth, REST endpoints & TF-IDF recommender
├── app.py                  # Streamlit multi-page frontend UI
├── schemas.py              # Pydantic request/response models
├── schema.sql              # SQLite relational database schema
├── seed.py                 # Database initialization & demo data seeder
├── requirements.txt        # Python dependencies
├── Dockerfile.backend      # Backend container definition (port 8000)
├── Dockerfile.frontend     # Frontend container definition (port 8501)
└── docker-compose.yml      # Multi-container orchestration
```

---

## Prerequisites & Downloads

- **Docker option:** [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- **Local option:** [Python 3.10+](https://www.python.org/downloads/)
- **Optional dataset reference:** [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection)

---

## Getting Started

### Option 1: Run with Docker Compose (Recommended)

```bash
docker-compose up --build
```

- **Frontend (Streamlit):** `http://localhost:8501`
- **Backend API (Swagger Docs):** `http://localhost:8000/docs`

### Option 2: Run Locally

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Initialize and seed the SQLite database:**
   ```bash
   python seed.py
   ```
3. **Start the FastAPI backend:**
   ```bash
   uvicorn main:app --reload --port 8000
   ```
4. **Start the Streamlit frontend (in a second terminal):**
   ```bash
   streamlit run app.py
   ```

### Default Demo Credentials
- **Admin:** `admin@ltic.com` / `Password123!`

---

## Core API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/register` | Register a new user (`intern`, `mentor`, or `admin`) |
| `POST` | `/login` | Authenticate and receive a JWT access token |
| `GET` | `/users`, `/interns` | List users and interns |
| `GET` / `PUT` | `/dossiers/{intern_id}` | View or update an intern's dossier and skills |
| `POST` / `GET` / `PATCH` | `/tasks` | Create, list, and update tasks & mentor feedback |
| `POST` / `GET` | `/recommendations/...` | Generate and retrieve TF-IDF project recommendations |
| `POST` / `GET` | `/messages` | Send messages and view conversations |
| `GET` | `/analytics/overview` | Fetch platform KPIs and summary analytics |

---

## Author

**Haydar Medi** — LTIC 3, Faculté des Sciences de Tunis (FST)
