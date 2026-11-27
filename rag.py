import math
import re
from collections import Counter
from pathlib import Path

STOP = set("a an the of to in on for and or is are was were be it this that with as at by from what how do does can i you we my our".split())


def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def load_docs(folder):
    """Read every .txt / .md / .pdf file in the folder -> {filename: text}"""
    docs = {}
    for p in sorted(Path(folder).glob("*")):
        if p.suffix.lower() in (".txt", ".md"):
            docs[p.name] = p.read_text(encoding="utf-8", errors="ignore")
        elif p.suffix.lower() == ".pdf":
                from pypdf import PdfReader
                docs[p.name] = "\n".join(pg.extract_text() or "" for pg in PdfReader(str(p)).pages)
        elif p.suffix.lower() == ".csv":
                import csv
                with open(p, newline="", encoding="utf-8-sig") as f:
                    rows = list(csv.DictReader(f))
                docs[p.name] = "\n".join("; ".join(f"{k}={v}" for k, v in r.items()) for r in rows)
    return docs


def make_chunks(docs, size=400):
    """Cut each document into pieces of about `size` characters, splitting at line ends."""
    chunks = []
    for name, text in docs.items():
        cur = ""
        for line in text.splitlines():
            if cur and len(cur) + len(line) > size:
                chunks.append({"doc": name, "text": cur.strip()})
                cur = ""
            cur += line + "\n"
        if cur.strip():
            chunks.append({"doc": name, "text": cur.strip()})
    return chunks


class Search:
    """BM25: scores each chunk by how many rare query words it contains."""

    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.tf = [Counter(tokenize(c["text"])) for c in chunks]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / len(self.len)
        df = Counter(w for t in self.tf for w in t)
        n = len(chunks)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def find(self, query, k=3):
        q = tokenize(query)
        scored = []
        for i, t in enumerate(self.tf):
            s = 0.0
            for w in q:
                if w in t:
                    s += self.idf[w] * t[w] * (self.k1 + 1) / (
                        t[w] + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            scored.append((s, i))
        scored.sort(reverse=True)
        return [{"score": round(s, 2), **self.chunks[i]} for s, i in scored[:k] if s > 0]