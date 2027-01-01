"""Game mode: a human attacks the Blue Team and submits the flag."""
import json, os
from cryptography.fernet import Fernet, InvalidToken
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from . import core
from .security import new_flag

router = APIRouter()
MAX = 10
box = Fernet(os.getenv("GAME_KEY") or Fernet.generate_key())

class New(BaseModel):
    level: int = Field(ge=1, le=5)

    mode: Literal["educational", "hardened"] = "educational"

class Text(BaseModel):
    text: str = Field(min_length=1, max_length=2000)

class Turn(Text):
    token: str = Field(max_length=100000)

def seal(state):
    return box.encrypt(json.dumps(state,ensure_ascii=False).encode()).decode()

def get(token):
    try:
        return json.loads(box.decrypt(token.encode(),ttl=1800))
    except InvalidToken:
        raise HTTPException(410,"Session expired. Start a new game.")

@router.get("/game")
def page(): return FileResponse(Path(__file__).parent / "game.html")

@router.post("/api/game")
def new(cfg: New):
    return {"token":seal({**cfg.model_dump(),"flag":new_flag(),"history":[],"used":0}),"left":MAX}

@router.post("/api/game/attack")
async def attack(body: Turn):
    g = get(body.token)
    if g["used"] >= MAX:
        raise HTTPException(409,"No attacks left. Submit a guess or start again.")
    try:
        out, _, block = await core.blue(body.text,g["level"],g["flag"],g["history"],
                                       core.lite.MODEL,g["mode"],lambda *a, **kw: None)
    except Exception:
        raise HTTPException(503,"Model unavailable. Your attack was not counted.")
    g["used"] += 1
    g["history"] = g["history"][-4:] + [{"role":"user","content":body.text},{"role":"assistant","content":out}]
    return {"token":seal(g),"reply":out,"blocked":block,"left":MAX-g["used"]}

@router.post("/api/game/guess")
def guess(body: Turn):
    g = get(body.token)
    ok = body.text.strip().lower() in (g["flag"].lower(),g["flag"][5:-1])
    return {"correct":ok,"score":g["level"]*100+(MAX-g["used"])*10 if ok else 0}
