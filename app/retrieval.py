"""Page-aware text extraction and small-corpus vector search in plain Python."""
import io
import json
import math
import re
from collections import Counter

from pypdf import PdfReader

from . import storage

MAX_BYTES = 15 * 1024 * 1024
MAX_CHARS = 1_200_000
STOP = set("""i a an the is it are to in of at that and how do does did if for or what
    why when explain which on was be as with about me can could you by would tell from
    my paper pdf please based describe these this there who where our also your
    show give meaning between mean""".split())


def split_pages(pages):
    """Keep PDF page boundaries and a short overlap between word windows."""
    chunks, count = [], 0
    for page, text in enumerate(pages, 1):
        count += len(text)
        if count > MAX_CHARS:
            raise ValueError("Too much text. Upload one chapter at a time.")
        words = text.replace("\x00", " ").split()
        for start in range(0, len(words), 92):
            chunks.append((page, " ".join(words[start:start+112])))
            if start + 112 >= len(words):
                break
    if not chunks:
        raise ValueError("No readable text. Please use a searchable PDF or a UTF-8 text file.")
    return chunks


def extract(name, raw):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Choose a nonempty file up to 15 MiB.")
    if name.lower().endswith(".txt"):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Save the text file as UTF-8 first.") from exc
        return 1, split_pages([text])
    if not name.lower().endswith(".pdf"):
        raise ValueError("Only .pdf and .txt files are supported.")
    try:
        pdf = PdfReader(io.BytesIO(raw))
        if pdf.is_encrypted:
            raise ValueError("Please upload an unencrypted PDF.")
        if len(pdf.pages) > 350:
            raise ValueError("Upload at most 350 pages at a time.")
        return len(pdf.pages), split_pages((page.extract_text() or "" for page in pdf.pages))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Cannot read this PDF. Try exporting it as text.") from exc


def terms(text):
    words = re.findall(r"[^\W_]+(?:\.\d+)?", text.lower())
    return [w for w in words if w not in STOP and (len(w) > 1 or w.isdigit())]


def cosine(x, y):
    if len(x) != len(y):
        raise ValueError("Incompatible vector lengths.")
    dot = sum(a*b for a, b in zip(x, y))
    norm = math.sqrt(sum(a*a for a in x) * sum(b*b for b in y))
    return dot/norm if norm else 0.0


def lexical_scores(question, rows):
    """Weight terms by rarity. A query matching only one generic word is weak."""
    q = Counter(terms(question))
    docs = [Counter(terms(r["body"])) for r in rows]
    frequency = Counter(word for doc in docs for word in doc)
    idf = {w: 1 + math.log((1+len(docs))/(1+frequency[w])) for w in frequency.keys() | q.keys()}

    def vector(counts):
        return {w: (1+math.log(n)) * idf[w] for w, n in counts.items()}

    def norm(vec):
        return math.sqrt(sum(v*v for v in vec.values())) or 1

    query = vector(q)
    for doc in docs:
        shared = q.keys() & doc.keys()
        if not shared or (len(q) >= 3 and len(shared) < 2):
            yield 0.0
            continue
        vec = vector(doc)
        dot = sum(query[w]*vec[w] for w in shared)
        yield dot/(norm(query)*norm(vec))


def search(question, doc=None, embed_query=None):
    rows = storage.passages(doc)
    scores = list(lexical_scores(question, rows))
    if rows and embed_query and all(r["vector"] for r in rows):
        query = embed_query([question])[0]
        for i, row in enumerate(rows):
            semantic = cosine(query, json.loads(row["vector"]))
            scores[i] = 0.45*scores[i] + 0.55*max(0.0, semantic - 0.30)
        method = "Hybrid search"
    else:
        method = "TF-IDF search"
    best = sorted(zip(scores, rows), key=lambda pair: -pair[0])[:3]
    sources = []
    for score, row in best:
        if score < max(0.055, 0.25*best[0][0]):
            break
        sources.append({"ref": len(sources)+1, "name": row["name"], "page": row["page"],
                        "text": row["body"], "score": round(score, 4)})
    return sources, method
