"""In Ubuntu with Ollama running, use python -m app.embed after adding papers."""
import json
import sys

import httpx

from . import ollama, storage


def index():
    storage.initialize()
    rows = [r for r in storage.passages() if r["vector"] is None]
    for start in range(0, len(rows), 16):
        batch = rows[start:start+16]
        vectors = ollama.embed([r["body"] for r in batch])
        with storage.database() as db:
            db.executemany("UPDATE passages SET vector=? WHERE id=?",
                           [(json.dumps(v), r["id"]) for r, v in zip(batch, vectors)])
        print(f"Embedded {start+len(batch)} / {len(rows)} new passages")
    print("Ready. Choose Local AI in HoloLab to use hybrid search.")


if __name__ == "__main__":
    try:
        index()
    except (httpx.HTTPError, KeyError, ValueError):
        sys.exit("Could not embed. Check Ollama in Ubuntu and run ollama pull all-minilm.")
