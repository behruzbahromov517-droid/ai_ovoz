from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models.models import User, Project, GenerationJob, JobStatus
from .auth import hash_password, verify_password, create_token, get_current_user, require_admin, require_super_admin
from .services.providers import ImageToVideoProvider, TextToSpeechProvider, TalkingPhotoProvider

app = FastAPI(title="ANIMORA AI API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)

class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class VoiceIn(BaseModel):
    text: str
    language: str = "uz"
    voice: str = "natural"
    speed: float = 1.0

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "ANIMORA AI"}

@app.post("/api/auth/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if len(data.password) < 8:
        raise HTTPException(422, "Password must contain at least 8 characters")
    exists = db.scalar(select(User).where(User.email == str(data.email)))
    if exists:
        raise HTTPException(409, "An account with this email already exists")
    user = User(name=data.name, email=str(data.email), password_hash=hash_password(data.password))
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": create_token(user.id), "token_type": "bearer", "user": {"id": user.id, "name": user.name, "email": user.email, "plan": user.plan, "credits": user.credits}}

@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == str(data.email)))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if user.is_blocked:
        raise HTTPException(403, "This account has been blocked")
    return {"access_token": create_token(user.id), "token_type": "bearer", "user": {"id": user.id, "name": user.name, "email": user.email, "plan": user.plan, "credits": user.credits}}

@app.get("/api/users/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "plan": user.plan, "credits": user.credits}

@app.post("/api/generation/image-to-video")
async def image_to_video(image: UploadFile = File(...), motion: str = Form("Natural Movement"), prompt: str = Form(""), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if image.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "Unsupported image format. Use JPG, JPEG, PNG or WEBP.")
    content = await image.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "Image exceeds 10 MB upload limit")
    if user.credits < 1:
        raise HTTPException(402, "Not enough credits")
    project = Project(user_id=user.id, title=prompt[:80] or motion, kind="photo-animation", prompt=prompt, metadata_json={"motion": motion, "filename": image.filename})
    db.add(project); db.flush()
    job = GenerationJob(project_id=project.id, user_id=user.id, provider="image-to-video", payload={"motion": motion, "prompt": prompt})
    db.add(job); db.commit(); db.refresh(job)

    try:
        result = await ImageToVideoProvider().create(content, prompt, motion)
        job.status = JobStatus.processing
        job.progress = 20
        job.payload = {**(job.payload or {}), "provider_response": result}
        db.commit()
        return {"job_id": job.id, "project_id": project.id, "status": job.status.value, "progress": job.progress}
    except HTTPException as exc:
        job.status = JobStatus.failed
        job.error = str(exc.detail)
        db.commit()
        raise

@app.post("/api/voice/generate")
async def voice_generate(data: VoiceIn, user: User = Depends(get_current_user)):
    if not data.text.strip():
        raise HTTPException(422, "Text is required")
    if len(data.text) > 5000:
        raise HTTPException(413, "Text exceeds 5000 characters")
    audio = await TextToSpeechProvider().create(data.text, data.voice)
    from fastapi.responses import Response
    return Response(content=audio, media_type="audio/mpeg", headers={"Content-Disposition": "attachment; filename=animora-voice.mp3"})

@app.get("/api/projects")
def projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Project).filter(Project.user_id == user.id).order_by(Project.created_at.desc()).all()
    return [{"id": r.id, "title": r.title, "kind": r.kind, "status": r.status.value, "output_url": r.output_url, "created_at": r.created_at.isoformat()} for r in rows]

@app.get("/api/admin/stats")
def admin_stats(user=Depends(require_admin), db: Session = Depends(get_db)):
    return {"users": db.query(User).count(), "projects": db.query(Project).count(), "generation_jobs": db.query(GenerationJob).count()}

@app.patch("/api/admin/users/{user_id}/block")
def block_user(user_id: str, block: bool = True, admin=Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    user.is_blocked = block
    db.commit()
    return {"id": user.id, "is_blocked": user.is_blocked}

@app.patch("/api/super-admin/users/{user_id}/role")
def set_role(user_id: str, role: str, admin=Depends(require_super_admin), db: Session = Depends(get_db)):
    if role not in ("user", "admin", "super_admin"):
        raise HTTPException(422, "Invalid role")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    user.role = role
    db.commit()
    return {"id": user.id, "role": user.role}

@app.post("/api/generation/talking-photo")
async def talking_photo(image: UploadFile = File(...), text: str = Form(""), audio: UploadFile | None = File(None), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if image.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "Unsupported image format. Use JPG, JPEG, PNG or WEBP.")
    image_bytes = await image.read()
    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(413, "Image exceeds 10 MB upload limit")
    if not text.strip() and audio is None:
        raise HTTPException(422, "Provide text or an audio file")
    audio_bytes = await audio.read() if audio else None
    if audio_bytes and len(audio_bytes) > 20 * 1024 * 1024:
        raise HTTPException(413, "Audio exceeds 20 MB upload limit")
    if user.credits < 1:
        raise HTTPException(402, "Not enough credits")

    project = Project(user_id=user.id, title=text[:80] or "Talking Photo", kind="talking-photo", prompt=text, metadata_json={"filename": image.filename, "has_audio": audio is not None})
    db.add(project); db.flush()
    job = GenerationJob(project_id=project.id, user_id=user.id, provider="talking-photo", payload={"text": text})
    db.add(job); db.commit(); db.refresh(job)
    try:
        result = await TalkingPhotoProvider().create(image_bytes, text, audio_bytes)
        job.status = JobStatus.processing
        job.progress = 20
        job.payload = {**(job.payload or {}), "provider_response": result}
        db.commit()
        return {"job_id": job.id, "project_id": project.id, "status": job.status.value, "progress": job.progress}
    except HTTPException as exc:
        job.status = JobStatus.failed
        job.error = str(exc.detail)
        db.commit()
        raise

@app.get("/api/generation/jobs/{job_id}")
def generation_job(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(GenerationJob, job_id)
    if not job or job.user_id != user.id:
        raise HTTPException(404, "Generation job not found")
    return {"id": job.id, "status": job.status.value, "progress": job.progress, "error": job.error, "output_url": job.payload.get("output_url") if job.payload else None}

@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(404, "Project not found")
    db.delete(project)
    db.commit()
    return {"deleted": True, "id": project_id}
