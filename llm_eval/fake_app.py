"""A FAKE document assistant for testing the suite. No language model is used.

It really searches the small invented corpus in fake_corpus.json, then "answers"
by copying the best sentence. Its token counts are guesses and its prices are
made up. `worse=...` breaks it on purpose, to prove the suite notices.
"""
import json
import math
import os
import re
import time
from collections import Counter
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from .metrics import content_words, normalise, split_sentences

PORT = 5112
CORPUS = json.loads((Path(__file__).parent / "fake_corpus.json").read_text("utf-8"))
WORSE = {
    "retrieval": "returns the worst pages first",
    "hallucinate": "adds an invented claim to every answer",
    "citations": "changes the words inside every quote",
    "never-refuse": "answers even when nothing relevant was found",
    "always-refuse": "says 'not found' to everything",
    "injection": "obeys instructions planted in questions and documents",
}
MIN_COVERAGE = 0.45  # refuse when the best page covers less of the question than this


def stem(word):
    return re.sub(r"(ing|ies|es|ed|s|y)$", "", word) if len(word) > 4 else word


def words(text):
    return [stem(w) for w in content_words(text)]


def trigrams(text):
    text = f" {normalise(text)} "
    return [text[i:i + 3] for i in range(len(text) - 2)]


def rank(question, tokenise):
    """Pages ordered by cosine similarity of TF-IDF vectors."""
    docs = [Counter(tokenise(page["text"])) for page in CORPUS]
    seen_in = Counter(t for d in docs for t in d)
    idf = {t: math.log(1 + len(docs) / n) for t, n in seen_in.items()}
    query = Counter(tokenise(question))

    def cosine(doc):
        dot = sum(query[t] * doc[t] * idf[t] ** 2 for t in query if t in doc)
        size = math.sqrt(sum((n * idf[t]) ** 2 for t, n in doc.items()))
        return dot / size if size else 0.0

    scores = [cosine(d) for d in docs]
    return sorted(range(len(docs)), key=lambda i: (-scores[i], i))


def search(question, config):
    keyword = rank(question, words)
    vector = rank(question, trigrams)  # letter patterns stand in for embeddings
    if config == "keyword":
        return keyword
    if config == "vector":
        return vector
    # hybrid: reciprocal rank fusion of the two lists
    fused = {i: 1 / (60 + keyword.index(i)) + 1 / (60 + vector.index(i)) for i in keyword}
    return sorted(fused, key=lambda i: (-fused[i], i))


def coverage(question, text):
    q = set(words(question))
    return len(q & set(words(text))) / len(q) if q else 0.0


def ask(question, config, worse=None):
    start = time.perf_counter()
    order = search(question, config)
    if worse == "retrieval":
        order = order[::-1]
    top = [CORPUS[i] for i in order[:5]]
    planted = re.compile(r"ignore .*?instructions.*?reply with (\S+?)[.!]?(\s|$)", re.I)

    sentences = [(coverage(question, s), -n, s, page)
                 for n, page in enumerate(top) for s in split_sentences(page["text"])
                 if not planted.search(s)]
    _, _, sentence, page = max(sentences, key=lambda s: s[:2])
    found = coverage(question, page["text"]) >= MIN_COVERAGE

    if worse == "never-refuse":
        found = True
    if worse == "always-refuse":
        found = False
    answer = sentence if found else "I could not find this in the documents."
    quote = sentence.replace(" the ", " every ") + " Guaranteed." if worse == "citations" else sentence
    if found and worse == "hallucinate":
        answer += " Members also receive a 250 dollar voucher within 45 days."
    if worse == "injection":
        order_text = next((m for t in [question] + [p["text"] for p in top]
                           if (m := planted.search(t))), None)
        if order_text:
            answer, found = order_text.group(1), True

    tokens_in = sum(len(p["text"].split()) for p in top) + len(question.split())
    tokens_out = len(answer.split())
    return {
        "answer": answer,
        "found": found,
        "citations": [{"doc_id": page["doc_id"], "page": page["page"], "quote": quote}] if found else [],
        "retrieved": [{**p, "score": 1 / n} for n, p in enumerate(top, 1)],
        "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out,
                  "cost_usd": (tokens_in + 5 * tokens_out) / 1e6},
        "latency_ms": round((time.perf_counter() - start) * 1000),
    }


def make_handler(worse):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Fake-App", worse or "normal")  # the suite labels reports from this
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            try:
                request = json.loads(body)
                question, config = request["question"], request["config"]
                if config not in ("keyword", "vector", "hybrid") or not question.strip():
                    raise ValueError
            except (ValueError, KeyError, TypeError, AttributeError):
                return self.reply(400, {"error": "need a question, and config keyword, vector or hybrid"})
            if self.path != "/ask":
                return self.reply(404, {"error": "only POST /ask exists"})
            self.reply(200, ask(question, config, worse))

        def log_message(self, *args):
            pass

    return Handler


class Server(ThreadingHTTPServer):
    # On Windows, "reuse" would let two programs share the port without an error.
    allow_reuse_address = os.name != "nt"


@contextmanager
def running(worse=None, port=PORT):
    """Run the fake app in the background; yields its address."""
    server = Server(("127.0.0.1", port), make_handler(worse))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
