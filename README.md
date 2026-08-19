# ◆ chat

A minimal, black-and-white chatbot that runs fully on your machine.

- **UI**: single-page website (HTML + CSS + JS) — messages stream in live as they're generated.
- **AI**: [Ollama](https://ollama.com/) running the `qwen3:4b` model locally (no cloud, no API key, no cost).
- **Web search**: optional — toggle it in the UI and the bot silently pulls in live web results to answer questions about current events.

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

### Backend (`app.py`)

**Web search (`search()`)**

1. Sends the user's question to DuckDuckGo via the `ddgs` library (no API key needed).
2. Retries up to 3 times with a 2-second pause — DuckDuckGo rate-limits aggressively, so a single request sometimes fails.
3. For each of the top 3 results it fetches the actual page and extracts readable text:
   - **Wikipedia pages** go through the MediaWiki *parse* API, which returns the rendered article HTML **including tables**. This matters because facts like "list of cabinet ministers" live in tables, and the normal text-only extract API skips them.
   - **Other pages** are fetched directly (`verify=False` tolerates sites with broken SSL certificates) and stripped down to `<p>`, `<li>`, and `<td>` blocks.
4. Returns up to ~8,000 characters per Wikipedia page, ~3,000 for other sites. If everything fails, it returns `""`.

**Prompt building (`chat()`)**

- The system prompt tells the model to answer *naturally*, to *never mention sources or the internet*, and to *never refuse* — so replies feel like a normal AI rather than a search-reporting robot.
- The web content is injected as `Background information:` (unlabelled as search results) so the model uses it to enrich its answer without referencing it.
- Today's date is always included so the model can answer date-sensitive questions correctly.

**Streaming**

- Ollama is called with `stream: true`, so tokens arrive one at a time.
- The backend forwards them to the browser as **Server-Sent Events** — each line is `data: {"token": "..."}` followed by a blank line, ending with `data: [DONE]`.
- The `think: true` option makes Ollama return the model's reasoning separately from the answer (`thinking` field), so the user only ever sees the clean final answer.

### Frontend (`templates/index.html`)

- **Black-and-white theme** — pure `#000`/`#fff`, monospace font, minimal borders.
- **Three controls**:
  - `web` button — toggles web search on/off (highlighted = on). Its state is sent with each message as `use_web`.
  - `+ new chat` button — clears the conversation (only client-side; each message is already independent).
  - input box + `send` button — also works with the Enter key.
- **Streaming display** — uses `fetch` + a `ReadableStream` reader. Each received SSE line is parsed and its token is appended to the bot's bubble, so text types out in real time.
- **Animations** — a fade-in when bubbles appear and a blinking cursor while waiting.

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

## Troubleshooting

- **`connection refused` to port 11434** — Ollama isn't running. Start it with `ollama serve`.
- **The bot gives answers without web info** — DuckDuckGo may have rate-limited you; the app silently falls back to the model's own knowledge. Wait a minute and retry.
- **Slow first reply** — the model needs to load into memory on the first request. Later replies are fast because `keep_alive: 30m` keeps it resident.
- **Model not found** — run `ollama pull qwen3:4b`.