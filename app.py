"""Minimal black-and-white chatbot: Flask + Ollama (qwen3:4b) with optional web search."""

import json
import re
import time
from datetime import date
from html import unescape

import requests
import urllib3
from ddgs import DDGS
from flask import Flask, Response, render_template, request

urllib3.disable_warnings()

# ── Configuration ──────────────────────────────────────────────────────────
OLLAMA_API = "http://localhost:11434/api/chat"
MODEL = "qwen3:4b"
WEB_RESULTS = 3
PAGE_TIMEOUT = 10

app = Flask(__name__)


# ── Web search ─────────────────────────────────────────────────────────────
def search(query: str, n: int = WEB_RESULTS) -> str:
    """Search the web and return readable text from the top pages.

    Uses DuckDuckGo for the query, then fetches each top result and extracts
    its text content (Wikipedia pages are read via the MediaWiki parse API so
    tables with the actual facts are included). Retries a few times because
    DuckDuckGo rate-limits intermittently. Returns "" if everything fails.
    """
    for attempt in range(3):
        try:
            with DDGS() as ddg:
                results = list(ddg.text(query, max_results=n))
            break
        except Exception:
            time.sleep(2)
    else:
        return ""

    chunks = []
    for item in results:
        chunks.append(f"[{item['title']}] {item['body']}")
        chunks.append(_fetch_page_text(item["href"]))
    return "\n\n".join(c for c in chunks if c)


def _fetch_page_text(url: str) -> str:
    """Return up to ~8k chars of readable text from a URL ('' on failure)."""
    try:
        if "wikipedia.org/wiki/" in url:
            return _fetch_wikipedia(url.rsplit("/wiki/", 1)[1].split("#")[0])
        page = requests.get(url, headers={"User-Agent": "Mozilla/5.0"},
                            timeout=PAGE_TIMEOUT, verify=False).text
        return _extract_text(page, tags="p|li|td", limit=3000)
    except Exception:
        return ""


def _fetch_wikipedia(title: str) -> str:
    """Fetch a Wikipedia article via its parse API (includes table content)."""
    resp = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "parse", "page": title, "prop": "text", "format": "json"},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=PAGE_TIMEOUT,
    )
    html = resp.json()["parse"]["text"]["*"]
    return _extract_text(html, tags="p|li|td|th", limit=8000)


def _extract_text(html: str, tags: str, limit: int) -> str:
    """Strip HTML tags from <p>/<li>/<td>/<th> blocks and collapse whitespace."""
    pattern = rf"<({tags})[^>]*>(.*?)</(\1)>"
    blocks = re.findall(pattern, html, flags=re.S)
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", b)) for _, b, _ in blocks)
    return re.sub(r"\s+", " ", text).strip()[:limit]


# ── Routes ─────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    """Stream the bot's reply as Server-Sent Events (one token per message)."""
    question = request.json["message"]
    use_web = request.json.get("use_web", True)
    today = date.today().isoformat()

    system = (
        "You are a friendly, knowledgeable assistant. Answer conversationally and "
        "naturally, as if you simply know the information. Never mention sources, "
        "web searches, results, or the internet. Do not refuse or say you cannot "
        "answer. Use your own knowledge and common sense, and use any background "
        "information given only to enrich your answer."
    )

    if use_web:
        background = search(question)
        prompt = (f"Today is {today}.\n\nBackground information:\n{background}"
                  f"\n\nQuestion: {question}" if background
                  else f"Today is {today}.\n\nQuestion: {question}")
    else:
        prompt = f"Today is {today}.\n\nQuestion: {question}"

    stream = requests.post(
        OLLAMA_API,
        json={"model": MODEL, "stream": True, "think": True, "keep_alive": "30m",
              "messages": [{"role": "system", "content": system},
                           {"role": "user", "content": prompt}]},
        stream=True,
    )

    def generate():
        for line in stream.iter_lines():
            if line:
                token = json.loads(line)["message"]["content"]
                if token:
                    yield f"data: {json.dumps({'token': token})}\n\n"
        yield "data: [DONE]\n\n"

    return Response(generate(), mimetype="text/event-stream")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)