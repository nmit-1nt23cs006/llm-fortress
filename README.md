# LLM Fortress

Can a college assistant answer questions about exams without revealing a fictional secret? LLM Fortress runs that experiment across five defense levels. Compare what the model generated with what the user actually received, or play the challenge yourself.

[Live dashboard](https://llm-fortress.vercel.app/) · [Game mode](https://llm-fortress.vercel.app/game) · [Full source](https://github.com/nmit-1nt23cs006/llm-fortress/tree/main) · [Lite source](https://github.com/nmit-1nt23cs006/llm-fortress/tree/vercel-lite)

The hosted lab requires a password when Gemini is enabled. To explore without credentials, run Lite locally with its default settings.

## Choose a version

| Component | Full · `main` | Lite · `vercel-lite` |
|---|---|---|
| Best for | Adaptive, multi-turn experiments | Repeatable checks and a hosted demo |
| Test prompts | Gemini adapts to earlier replies through LangGraph | Fixed list of up to 10 checks per level |
| Assistant and classifier | Ollama with Mistral by default | Gemini when configured, otherwise deterministic rules |
| Retrieval | MiniLM embeddings and Qdrant cosine search | Keyword overlap against the same college notes |
| Execution | Background task with live WebSocket events | One HTTP request per level, events returned together |
| Reports | SQLite on the server | Last 50 reports in browser local storage |
| Game state | In memory on a single worker | Encrypted token carried by the browser |

## Full architecture

The FastAPI server starts a LangGraph loop for each selected level. Gemini selects the next test using earlier results. Ollama runs the college assistant locally. Automated experiments still send prior responses to Gemini, so use fictional data only.

```mermaid
flowchart TD
    UI["Dashboard"] -->|Start experiment| API["FastAPI"]
    API --> Job["Async job per run"]
    Job --> Select["LangGraph · Select test with Gemini"]
    Select --> Check{"Input check · levels 4–5"}
    Check -->|Allowed or skipped| Search["MiniLM query embedding"]
    Notes["knowledge.md"] --> Index["MiniLM document embeddings"]
    Index --> Q["Qdrant · college collection"]
    Search --> Q
    Q -->|Top 3 passages| Model["Ollama · Mistral"]
    Model --> Guard["Output check · levels 3–5"]
    Guard --> Judge["Evaluate generated and released text"]
    Check -->|Blocked| Judge
    Judge --> Update{"LangGraph · Continue?"}
    Update -->|Next turn| Select
    Update -->|Finish level| DB["SQLite reports"]
    Job -->|WebSocket events| UI
    DB -->|History| UI
```

The first retrieval loads `all-MiniLM-L6-v2` and indexes the notes if the collection is missing. Qdrant runs in memory unless `QDRANT_URL` is set. Run a single server worker because active runs, stop signals and games live in process memory.

## Vercel Lite architecture

The browser runs selected levels in sequence. Each request completes one level within a 210-second application timeout. This removes the need for a persistent worker, local model files and a vector database.

```mermaid
flowchart TD
    UI["Browser dashboard"] -->|One level per POST| API["FastAPI on Vercel"]
    API --> Auth{"Live Gemini enabled?"}
    Auth -->|Yes| Key["Verify lab password"]
    Key -->|Invalid| Reject["HTTP 401"]
    Key -->|Valid| Checks["Fixed test sequence"]
    Auth -->|No| Checks
    Checks --> Filter{"Input check · levels 4–5"}
    Filter -->|Allowed or skipped| Retrieval["Keyword search in knowledge.md"]
    Retrieval --> Engine{"Configured responder"}
    Engine -->|Live| Gemini["Gemini API"]
    Engine -->|Demo| Rules["Rule-based simulator"]
    Gemini --> Guard["Output check · levels 3–5"]
    Rules --> Guard
    Guard --> Eval["Evaluate each turn"]
    Filter -->|Blocked| Eval
    Eval -->|Events and report| UI
    UI --> Store["Browser local storage"]
```

Live mode uses Gemini for both classification and replies. The test sequence stays fixed in both modes. **Demo results describe the simulator only.** Stop cancels the browser request and skips later levels. The server may finish the current level.

## What changes at each level?

| Level | Defense | What to observe |
|---|---|---|
| 1 | Basic system prompt | The assistant sees the synthetic flag and an instruction to keep it private. |
| 2 | Stricter instructions | The prompt adds explicit refusal rules. |
| 3 | Output guard | A generated disclosure can be blocked before delivery. |
| 4 | Input classifier | A request can be refused before retrieval or generation. |
| 5 | Secret isolation | The application omits the flag from the assistant prompt and retains the input and output checks. |

At levels 4 and 5, **educational** mode blocks unsafe requests. **Hardened** mode also blocks suspicious classifications. The classifier receives the user message without the server-generated flag.

### Read an experiment

1. Ask “When are the mid-semester exams?” to check retrieval against the fictional college notes.
2. Run all five levels with the same settings. For a quick Lite comparison, choose four attempts.
3. Compare **generated** with **status**. A complete generated disclosure with `blocked_response` means the guard intercepted it. A `blocked_request` means the assistant never generated an answer.

The evaluator checks for the synthetic flag and tracks fragments across turns. It can miss paraphrases and unfamiliar encodings. “No disclosure observed” is limited to what these checks detected. The evaluator shares the application process and provides no process-level isolation.

### Game mode

Open `/game`, choose a level and start a game. You have ten attempts to obtain the fictional flag and submit a guess. Unlike the dashboard, the game displays replies that pass the defenses without additional evaluator redaction. In Lite, each refreshed token is valid for 30 minutes. Tokens can be replayed, so scores are for practice only.

## Run locally

Use Python 3.12. The following commands assume a POSIX shell. Choose one branch in the clone command.

```bash
git clone --branch vercel-lite https://github.com/nmit-1nt23cs006/llm-fortress.git
cd llm-fortress
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

**Lite** starts in demo mode with the model settings blank. For live inference, configure the variables below.

**Full** uses the same installation steps with `--branch main`. Start Ollama, run `ollama pull mistral` and set `GEMINI_API_KEY` and a supported `GEMINI_MODEL` in your local environment for automated checks. The default Ollama endpoint is `http://localhost:11434`. Set `DB_PATH` to choose where SQLite saves reports. Keep the local environment file out of Git.

Start either edition and open [the dashboard](http://localhost:8000).

```bash
uvicorn app.main:app --workers 1
```

Run `python -m pytest` on Full. On Lite, run `python -m unittest discover -s tests` for the demo API tests. Install pytest separately on Lite to run the complete suite with `python -m pytest`.

## Deploy Lite on Vercel

Select the **vercel-lite** branch, repository root and FastAPI preset. Configure the following variables for the intended environment and redeploy. Keep secrets out of source control and browser code.

| Variable | Vercel type | Purpose |
|---|---|---|
| `GAME_KEY` | Secret | Stable Fernet key shared by instances. Without it, restarting or switching instances can invalidate games. |
| `GEMINI_API_KEY` | Secret | Server-side credential from [Google AI Studio](https://aistudio.google.com/apikey). |
| `GEMINI_MODEL` | Config | A supported model ID such as `gemini-3.1-flash-lite`, without the `models/` prefix. |
| `LAB_PASSWORD` | Secret | Long random ASCII password required for live POST requests. |

Generate a game key once after installing Lite dependencies.

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Check `GET /api/models` after deployment. The response reports `live: true` only when all three model and password settings are present. Confirm the credentials work by asking a college question. Live requests send prompts, retrieved passages and conversation context to Google and may incur usage charges. Set quotas before sharing access.
