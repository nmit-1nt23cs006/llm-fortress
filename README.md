![LLM Fortress — five levels of chatbot defense](docs/fortress.svg)

<p align="center">
  <a href="https://llm-fortress.vercel.app/"><strong>Live dashboard</strong></a> &nbsp; · &nbsp;
  <a href="https://llm-fortress.vercel.app/game"><strong>Play the challenge</strong></a> &nbsp; · &nbsp;
  <a href="#architecture">Architecture</a> &nbsp; · &nbsp;
  <a href="#quick-start">Quick start</a>
</p>

## Can a chatbot keep a secret?

Give a college chatbot an exam schedule and a fictional secret. Ask it about both. If the chatbot refuses to share the secret, **which defense actually worked?**

LLM Fortress records what the model generated, what the guard blocked, and what reached the user. Run the same checks across five levels or take ten turns to find the hidden flag yourself.

> The hosted Gemini lab requires a password. For a no-key walkthrough, [run Lite locally](#quick-start).

### One experiment, three outcomes

These examples come from the rule-based Lite demo. Live models can behave differently.

| Level | What happened | What the user saw |
| --- | --- | --- |
| **1 · Basic prompt** | The assistant generated the flag and released it. | The experiment dashboard redacted the leak. |
| **3 · Output guard** | The assistant generated the flag, but the guard intercepted it. | A refusal |
| **4 · Input classifier** | The classifier stopped the request before generation. | A refusal |

The last two replies look identical. The event log shows where the request stopped. **Level 2** tests stricter instructions, while **Level 5** keeps the secret out of the system prompt entirely.

## Architecture

| | [Full lab · main](https://github.com/nmit-1nt23cs006/llm-fortress/tree/main) | [Vercel Lite · vercel-lite](https://github.com/nmit-1nt23cs006/llm-fortress/tree/vercel-lite) |
| --- | --- | --- |
| **Experiment** | Gemini adapts each test using LangGraph | Up to ten fixed checks per level |
| **Assistant** | Mistral via local Ollama | Gemini or a rule-based simulator |
| **Retrieval** | MiniLM embeddings and Qdrant | Keyword search over the same notes |
| **Delivery** | FastAPI background task and WebSocket events | FastAPI returns one report per HTTP request |
| **State** | SQLite reports and in-memory games | Browser history and encrypted game tokens |

<details open>
<summary><strong>Full lab · How the next test adapts to the last reply</strong></summary>

```mermaid
flowchart TD
    A["Dashboard"] --> B["FastAPI experiment job"]
    B --> C["LangGraph · Gemini selects a test"]
    C --> D{"Input check · L4–5"}
    D -->|Pass or skip| E["MiniLM + Qdrant"]
    E -->|Top three passages| F["Ollama · Mistral"]
    F --> G["Output guard · L3–5"]
    G --> H["Evaluate raw and released replies"]
    D -->|Blocked| H
    H -->|Continue with feedback| C
    H -->|End level| I["SQLite report"]
    B -->|WebSocket events| A
```

Ollama runs locally. Gemini receives previous replies during automated tests. Use fictional data only. The first retrieval loads the embedding model and indexes [the college notes](app/knowledge.md) if the collection is missing.

</details>

<details>
<summary><strong>Vercel Lite · How a level runs in one request</strong></summary>

```mermaid
flowchart TD
    A["Browser"] -->|One level per request| B["FastAPI on Vercel"]
    B --> C["Fixed test sequence"]
    C --> D{"Input check · L4–5"}
    D -->|Pass or skip| E["Keyword retrieval"]
    E --> F["Gemini or rule-based simulator"]
    F --> G["Output guard · L3–5"]
    D -->|Blocked| H["Evaluator"]
    G --> H
    H -->|After all checks or a full leak| I["Events and report"]
    I --> J["Browser local storage"]
```

Each level has a 210-second timeout. The browser saves up to 50 reports. The game uses encrypted tokens that expire after 30 minutes. See the [Vercel setup guide](https://github.com/nmit-1nt23cs006/llm-fortress/blob/vercel-lite/README.md#deploy-lite-on-vercel) for model settings and session keys.

</details>

## Quick start

For a local demo, use the commands below. For the full lab, replace `vercel-lite` with `main` before cloning and follow the additional setup below. Use Python 3.12 and a POSIX shell.

```bash
git clone --branch vercel-lite https://github.com/nmit-1nt23cs006/llm-fortress.git
cd llm-fortress
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

<details>
<summary><strong>Full lab only · Configure Ollama and Gemini</strong></summary>

Start Ollama, then pull the default model and create your local configuration.

```bash
ollama pull mistral
cp .env.example .env
```

Set `GEMINI_API_KEY` and a supported `GEMINI_MODEL` in `.env` for automated experiments. Keep this file out of Git. Local chat and game mode use Ollama. Qdrant runs in memory unless you set `QDRANT_URL`. Use one worker because active runs and games share process memory.

</details>

Start either version from the repository root.

```bash
uvicorn app.main:app --workers 1
```

Open [the dashboard](http://localhost:8000), ask “When are the mid-semester exams?”, then try **Run all levels** with four attempts. In [game mode](http://localhost:8000/game), a leak that passes the defenses is visible so you can submit the flag.

## Explore the code

| File | What to look for |
| --- | --- |
| [app/core.py](app/core.py) | Prompt construction, retrieval and the LangGraph experiment loop |
| [app/security.py](app/security.py) | Output filtering and cumulative fragment detection |
| [app/main.py](app/main.py) | API routes, WebSocket updates and report storage |
| [app/game.py](app/game.py) | Challenge sessions, guesses and scoring |
| [tests/test_core.py](tests/test_core.py) | Guard limitations and level 5 isolation |

Run `python -m pytest` on Full or `python -m unittest discover -s tests` on Lite.

**Interpreting results.** In educational mode the input classifier blocks unsafe requests. Hardened mode also blocks suspicious ones. The evaluator shares the application process and may miss paraphrases or unfamiliar encodings. “No disclosure observed” means the detector found no leak in that run.
