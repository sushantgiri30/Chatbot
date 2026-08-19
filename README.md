# ◆ chatbot



A minimal, black-and-white chatbot that runs fully on your machine.

- UI: single-page website (HTML + CSS + JS) — messages stream in live as they're generated.
- AI: [Ollama](https://ollama.com/) running the `qwen3:4b` model locally (no cloud, no API key, no cost).
- Web search: optional — toggle it in the UI and the bot silently pulls in live web results to answer questions about current events.

---

## Quick start

```bash
# 1. Make sure Ollama is installed and running
ollama serve

# 2. Pull the model (only once)
ollama pull qwen3:4b

# 3. Create the Python environment (only once)
python3 -m venv venv
./venv/bin/pip install flask requests ddgs

# 4. Start the chatbot
./venv/bin/python app.py
```

Open **http://127.0.0.1:8000** in your browser and start typing.

---

## How it works

### Architecture

```
Browser (index.html)
   │  POST /api/chat  {message, use_web}
   ▼
Flask app (app.py)
   │  (optional) search() → DuckDuckGo + fetch top pages
   ▼
Ollama (qwen3:4b)  — runs locally, streams tokens
   │  SSE stream:  data: {"token": "..."}
   ▼
Browser renders tokens as they arrive
```

### File layout

| File                    | Purpose |
|-------------------------|---------|
| `app.py`                | Flask backend: web search, prompt building, and streaming to the browser |
| `templates/index.html`  | The entire frontend: layout, styling, and streaming logic |
| `.env`                  | Environment variables (currently unused since Ollama needs no key) |
| `venv/`                 | Isolated Python environment with the installed dependencies |


---

## Configuration

All settings live at the top of `app.py`:

| Constant | Default | What it does |
|----------|---------|--------------|
| `OLLAMA_API` | `http://localhost:11434/api/chat` | Where Ollama listens |
| `MODEL` | `qwen3:4b` | The local model to use |
| `WEB_RESULTS` | `3` | How many search results to fetch |
| `PAGE_TIMEOUT` | `10` | Seconds to wait per page fetch |

To change the model (e.g. a bigger one like `qwen3.5:latest`), edit `MODEL` and make sure it's pulled with `ollama pull <name>`.

---
