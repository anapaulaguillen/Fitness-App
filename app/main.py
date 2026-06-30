import os
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from app.database import Database
from app.garmin_sync import sync_garmin_data
from app.ai_chat import get_ai_response

load_dotenv()

app = FastAPI(title="Fitness Tracker")
db = Database()

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    return FileResponse("static/index.html")


@app.post("/api/sync")
async def sync():
    email = os.getenv("GARMIN_EMAIL")
    password = os.getenv("GARMIN_PASSWORD")
    if not email or not password:
        raise HTTPException(400, "Set GARMIN_EMAIL and GARMIN_PASSWORD in .env")
    result = sync_garmin_data(db, email, password)
    if not result["success"]:
        raise HTTPException(500, result["error"])
    return result


@app.get("/api/metrics")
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


@app.post("/api/chat")
async def chat(body: ChatRequest):
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise HTTPException(400, "Set ANTHROPIC_API_KEY in .env")
    context = db.get_metrics_context(days=14)
    response = get_ai_response(body.message, body.history, context)
    return {"response": response}
