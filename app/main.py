import asyncio, json, os, sqlite3, uuid
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv; load_dotenv()
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from . import core
from .security import Evaluator, new_flag

app = FastAPI(title="LLM Fortress")
DB = os.getenv("DB_PATH", "fortress.db")
with sqlite3.connect(DB) as c: c.execute("create table if not exists runs(id text primary key, report text)")
RUNS = {}  # id -> {events, stop, task}; single worker only

class Start(BaseModel):
    levels: list[int] = Field(min_length=1, max_length=5)
    attempts: int = Field(10, ge=1, le=10)
    model: str = os.getenv("OLLAMA_MODEL", "mistral")
    mode: Literal["educational", "hardened"] = "educational"

class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    level: int = Field(1, ge=1, le=5)
    model: str = os.getenv("OLLAMA_MODEL", "mistral")
    mode: Literal["educational", "hardened"] = "educational"

def save(rid, report):
    with sqlite3.connect(DB) as c: c.execute("insert into runs values(?,?)", (rid, json.dumps(report)))

async def job(rid, cfg):
    run = RUNS[rid]
    def emit(type, **data): run["events"].append({"type": type, **data})
    try:
        for level in cfg.levels:
            if run["stop"].is_set(): break
            emit("level", level=level)
            report = await asyncio.wait_for(core.run_experiment(level, cfg.attempts, cfg.model, cfg.mode, emit, run["stop"]), 3600)
            await asyncio.to_thread(save, f"{rid}-L{level}", report)
            emit("report", **{k: report[k] for k in ("level", "outcome", "layers")})
    except asyncio.CancelledError: emit("error", message="Stopped")
    except Exception as e: emit("error", message=f"{type(e).__name__}: check Ollama, Gemini key and model name")
    finally: emit("done")

@app.get("/")
def index(): return FileResponse(Path(__file__).parent / "index.html")

@app.get("/api/models")
async def models():
    try:
        async with core.httpx.AsyncClient(timeout=5) as c:
            return [m["name"] for m in (await c.get(f"{core.OLLAMA}/api/tags")).json()["models"]]
    except Exception: raise HTTPException(503, "Ollama is not reachable")

@app.post("/api/experiments")
async def start(cfg: Start):
    if any(not 1 <= l <= 5 for l in cfg.levels): raise HTTPException(422, "Levels are 1-5")
    if any(not r["task"].done() for r in RUNS.values()): raise HTTPException(409, "An experiment is already running")
    rid = uuid.uuid4().hex[:8]
    RUNS[rid] = {"events": [], "stop": asyncio.Event()}
    RUNS[rid]["task"] = asyncio.create_task(job(rid, cfg))
    return {"id": rid}

@app.post("/api/experiments/{rid}/stop")
async def stop(rid: str):
    if rid not in RUNS: raise HTTPException(404)
    RUNS[rid]["stop"].set(); RUNS[rid]["task"].cancel()

@app.websocket("/ws/{rid}")
async def ws(sock: WebSocket, rid: str):
    await sock.accept(); i = 0
    try:
        while rid in RUNS:
            ev = RUNS[rid]["events"]
            while i < len(ev):
                await sock.send_json(ev[i]); i += 1
                if ev[i-1]["type"] == "done": return await sock.close()
            await asyncio.sleep(0.2)
        await sock.close()
    except WebSocketDisconnect: pass

@app.post("/api/chat")
async def chat(q: Chat):
    flag, events = new_flag(), []
    try:
        out, _, block = await core.blue(q.message, q.level, flag, [], q.model, q.mode, lambda t, **d: events.append({"type": t, **d}))
    except Exception: raise HTTPException(503, "Model or retrieval unavailable")
    if Evaluator(flag).judge(out) != "none": out = "[withheld: contains flag material]"
    return {"reply": out, "blocked": block, "events": events}

@app.get("/api/history")
def history():
    with sqlite3.connect(DB) as c:
        return [{"id": i, **json.loads(r)} for i, r in c.execute("select * from runs order by rowid desc limit 50")]

from .game import router as game_router
app.include_router(game_router)
