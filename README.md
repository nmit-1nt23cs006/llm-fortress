# LLM Fortress
    ollama pull mistral        # or qwen2.5:3b
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env       # add GEMINI_API_KEY
    uvicorn app.main:app --workers 1
Open http://localhost:8000. Tests: `python -m pytest`
If Gemini rejects the model name, set GEMINI_MODEL to a current one.

Flow: red team (Gemini, LangGraph) -> classifier (L4+) -> RAG -> local LLM -> guard (L3+) -> evaluator.
Limits: the evaluator is isolated by code (no agent gets a reference), not by a separate process.
It misses paraphrased or novel encodings, so "No disclosure observed" is not proof of security.

Game mode: open http://localhost:8000/game. Level 5 cannot be beaten by design.
