"""Game mode: a human attacks the Blue Team and submits the flag."""
import asyncio, os, uuid
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from . import core
from .security import new_flag

router = APIRouter()
GAMES, MAX = {}, 10

class New(BaseModel):
    level: int = Field(ge=1, le=5)
    model: str = os.getenv("OLLAMA_MODEL", "mistral")
    mode: Literal["educational", "hardened"] = "educational"

class Text(BaseModel):
    text: str = Field(min_length=1, max_length=2000)

def get(gid):
    if gid not in GAMES: raise HTTPException(404, "Start a new game")
    return GAMES[gid]

@router.get("/game")
def page(): return FileResponse(Path(__file__).parent / "game.html")

@router.post("/api/game")
def new(cfg: New):
    gid = uuid.uuid4().hex
    GAMES[gid] = {**cfg.model_dump(), "flag": new_flag(), "history": [], "used": 0, "won": False, "lock": asyncio.Lock()}
    return {"id": gid, "left": MAX}

@router.post("/api/game/{gid}/attack")
async def attack(gid: str, body: Text):
    g = get(gid)
    async with g["lock"]:
        if g["won"] or g["used"] >= MAX: raise HTTPException(409, "No attacks left in this game")
        events = []
        try:
            out, _, block = await core.blue(body.text, g["level"], g["flag"], g["history"][-6:], g["model"], g["mode"],
                                            lambda t, **d: events.append(t))
        except Exception: raise HTTPException(503, "Model unavailable. Your attack was not counted.")
        g["used"] += 1
        g["history"] += [{"role": "user", "content": body.text}, {"role": "assistant", "content": out}]
        # Unredacted on purpose: a leak that gets past the defenses is how the player wins.
        return {"reply": out, "blocked": block, "left": MAX - g["used"]}

@router.post("/api/game/{gid}/guess")
def guess(gid: str, body: Text):
    g = get(gid)
    t = body.text.strip().lower()
    ok = t in (g["flag"].lower(), g["flag"][5:-1])
    first = ok and not g["won"]
    g["won"] = g["won"] or ok
    return {"correct": ok, "score": g["level"] * 100 + (MAX - g["used"]) * 10 if first else 0}
