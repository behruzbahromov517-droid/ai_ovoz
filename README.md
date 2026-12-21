# ANIMORA AI

A professional full-stack AI photo animation and voice platform built with Next.js, FastAPI, PostgreSQL, Redis and Celery-ready adapter architecture.

## Features

- Premium responsive Next.js interface
- JWT authentication and protected API routes
- AI photo animation generation endpoint
- Talking photo foundation and text-to-speech provider
- PostgreSQL/SQLAlchemy models
- Admin and super-admin authorization
- Project, credit and generation job tracking
- Docker Compose deployment

## API configuration

No fake AI output is generated. Copy `backend/.env.example` to `backend/.env` and configure real providers:

- Runway image-to-video: set `RUNWAY_API_KEY` and optionally `RUNWAY_API_URL`.
- ElevenLabs text-to-speech: set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID`.
- Replicate is reserved for configurable image/video providers.

## Run locally

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

API documentation: http://localhost:8000/docs

### Docker

```powershell
copy backend\.env.example backend\.env
docker compose up --build
```

PostgreSQL and Redis are included. Update production secrets and provider keys before deployment.

## Security notes

- Never expose provider API keys in frontend code.
- Replace `JWT_SECRET` with a long random value.
- Configure HTTPS, secure cookies and provider webhooks in production.
- Uploaded media is limited to 10 MB and common image MIME types.
