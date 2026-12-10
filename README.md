# AccessLearn – University Accessibility AI Agent Platform

AccessLearn converts university lecture materials (`.pdf`, `.pptx`, `.docx`) into accessible learning formats using a **seven-agent LangGraph workflow** powered by **Google Gemini**, **FastAPI**, **React**, **TypeScript**, and **Tailwind CSS**.

## Project Structure

- `backend/` – Python FastAPI server, document extraction (`PyMuPDF`, `python-pptx`, `python-docx`), Google Gemini client (`google-genai`), TTS audio (`gTTS` + `pyttsx3` fallback), and 7-agent LangGraph workflow.
- `frontend/` – React + TypeScript + Tailwind CSS dashboard with dark navy sidebar, white canvas, and purple/blue accents.

## Quick Start (Local)

### 1. Set Up PostgreSQL Database
AccessLearn uses **PostgreSQL** via SQLAlchemy and Alembic migrations (`DATABASE_URL` in `backend/.env`).

- **Option A — Local PostgreSQL (e.g., PostgreSQL 18):**
  1. Create a database named `accesslearn`:
     ```powershell
     & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE accesslearn;"
     ```
  2. Set `DATABASE_URL` in `backend/.env`:
     ```env
     DATABASE_URL=postgresql+psycopg://postgres:YOUR_POSTGRES_PASSWORD@127.0.0.1:5432/accesslearn
     ```

- **Option B — Docker Compose (optional easy setup):**
  1. Start PostgreSQL from the project root:
     ```powershell
     docker compose up -d
     ```
  2. Set `DATABASE_URL` in `backend/.env`:
     ```env
     DATABASE_URL=postgresql+psycopg://accesslearn:accesslearn_password@127.0.0.1:5432/accesslearn
     ```

- **Initialize / Migrate Tables:**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe init_db.py
  ```

### 2. Configure your Gemini API Key
Open `backend/.env` and set your key (or paste it inside the **Settings** tab in the UI):

```env
GEMINI_API_KEY=your_google_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

### 3. Start the Backend (Terminal 1)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 4. Start the Frontend (Terminal 2)
```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser.
