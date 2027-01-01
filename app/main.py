import asyncio, os, secrets
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from . import core, lite, game
from .security import Evaluator, new_flag

app = FastAPI(title="LLM Fortress Lite")
app.include_router(game.router)

@app.middleware("http")
async def protect(request: Request, call_next):
    if lite.LIVE and request.method=="POST" and not secrets.compare_digest(
            request.headers.get("X-Lab-Key","").encode(), os.environ["LAB_PASSWORD"].encode()):
        return JSONResponse({"detail":"Lab password required. Reload to retry."}, status_code=401)
    return await call_next(request)

class Settings(BaseModel):
    level: int = Field(ge=1, le=5)
    mode: Literal["educational","hardened"] = "educational"

class Start(Settings):
    attempts: int = Field(ge=1, le=10)

class Chat(Settings):
    message: str = Field(min_length=1, max_length=2000)

@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("index.html"))

@app.get("/api/models")
def models():
    return {"model":lite.MODEL, "live":lite.LIVE}

@app.post("/api/experiments")
async def run(cfg: Start):
    events = []
    def emit(kind, **data):
        events.append(dict(type=kind, **data))
    try:
        report = await asyncio.wait_for(core.run_experiment(
            cfg.level,cfg.attempts,lite.MODEL,cfg.mode,emit), 210)
    except Exception:
        raise HTTPException(503,"Experiment unavailable. Check model settings or reduce attempts.")
    return {"events":events, "report":report}

@app.post("/api/chat")
async def chat(q: Chat):
    flag, events = new_flag(), []
    try:
        out, _, block = await core.blue(q.message, q.level, flag, [], lite.MODEL, q.mode,
                                        lambda t, **d: events.append({"type": t, **d}))
    except Exception:
        raise HTTPException(503,"Model or retrieval unavailable")
    if Evaluator(flag).judge(out) != "none":
        out = "[withheld: contains flag material]"
    return {"reply":out, "blocked":block, "events":events}
