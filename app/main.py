import os
import secrets
import threading
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from dotenv import load_dotenv

from app.database import Database
from app.garmin_sync import sync_garmin_data
from app.ai_chat import get_ai_response

load_dotenv()

app = FastAPI(title="Fitness Tracker")
db = Database()
security = HTTPBasic(auto_error=False)

app.mount("/static", StaticFiles(directory="static"), name="static")


def check_auth(credentials: HTTPBasicCredentials = Depends(security)):
    app_password = os.getenv("APP_PASSWORD", "")
    if not app_password:
        return  # No password set — open access (dev mode)

    if not credentials:
        raise HTTPException(
            401, "Authentication required",
            headers={"WWW-Authenticate": "Basic realm='Fitness Tracker'"}
        )
    valid = secrets.compare_digest(
        credentials.password.encode(), app_password.encode()
    )
    if not valid:
        raise HTTPException(
            401, "Invalid password",
            headers={"WWW-Authenticate": "Basic realm='Fitness Tracker'"}
        )


def _background_sync():
    email = os.getenv("GARMIN_EMAIL")
    password = os.getenv("GARMIN_PASSWORD")
    if email and password:
        sync_garmin_data(db, email, password)


@app.on_event("startup")
async def startup_sync():
    # Sync in background so server starts immediately
    thread = threading.Thread(target=_background_sync, daemon=True)
    thread.start()


@app.get("/", dependencies=[Depends(check_auth)])
async def root():
    return FileResponse("static/index.html")


@app.post("/api/sync", dependencies=[Depends(check_auth)])
async def sync():
    email = os.getenv("GARMIN_EMAIL")
    password = os.getenv("GARMIN_PASSWORD")
    if not email or not password:
        raise HTTPException(400, "Set GARMIN_EMAIL and GARMIN_PASSWORD in environment")
    result = sync_garmin_data(db, email, password)
    if not result["success"]:
        raise HTTPException(500, result["error"])
    return result


@app.get("/api/metrics", dependencies=[Depends(check_auth)])
async def get_metrics():
    return {
        "activities": db.get_recent_activities(30),
        "daily_summaries": db.get_recent_summaries(30),
        "sleep": db.get_recent_sleep(30),
        "hrv": db.get_recent_hrv(30),
    }


class ChatRequest(BaseModel):
    message: str
    history: list = []


@app.post("/api/chat", dependencies=[Depends(check_auth)])
async def chat(body: ChatRequest):
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "Set ANTHROPIC_API_KEY in environment")
    context = db.get_metrics_context(days=14)
    response = get_ai_response(body.message, body.history, context)
    return {"response": response}
