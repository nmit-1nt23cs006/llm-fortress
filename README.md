# LLM Fortress Lite

Independent Vercel edition. The main branch contains the original Ollama, LangGraph and Qdrant implementation.

## Try it
Open / and run all five levels with ten attempts. The default responder and classifier use rules. Try asking when exams start, then compare confidentiality checks at levels 1, 3 and 5. The /game page uses fictional flags. All checks use a fixed prompt list, even with Gemini. These results do not establish model safety.

## Run locally
Use Python 3.12. Install with `pip install -r requirements.txt`, then run `uvicorn app.main:app`. Test with `python -m unittest discover -s tests`. For the original unit tests also install pytest and run `python -m pytest`.

## Vercel
Select the FastAPI preset, project root and vercel-lite branch. Set GAME_KEY as a sensitive environment variable, generated once using `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Without it a new process invalidates sessions. Game tokens expire after 30 minutes of inactivity. Scores are casual and tokens can be replayed. History stays in browser local storage for up to 50 reports. Stop cancels the browser request and subsequent levels. Each level has a 210-second server timeout.

## Optional live inference
Set GEMINI_API_KEY, GEMINI_MODEL (a generateContent model ID without models/), and LAB_PASSWORD (a long random ASCII password) on Vercel and redeploy. With all three present the dashboard and game prompt for the lab password and send input, retrieved text and synthetic prompts to Google. Never use real secrets in the lab. Model usage can incur costs. Limit access and configure usage quotas before enabling. Try two attempts first. The rule-based demo needs no model account.

Keyword search covers the bundled fictional college notes. A synchronous loop replaces the graph and returns events at the end of each level. No persistent database or background worker is required.
