import json
import hashlib
import threading
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INDEX_FILE = DATA_DIR / "rag_index.json"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

_index = []
_index_lock = threading.Lock()
_available = False


def _check_deps():
    global _available
    try:
        import numpy
        _available = True
    except ImportError:
        _available = False


_check_deps()


def _simple_embed(text: str) -> list[float]:
    words = text.lower().split()
    vec = {}
    for i, w in enumerate(words):
        h = hashlib.md5(w.encode()).digest()
        val = int.from_bytes(h[:4], "big") / 2**32
        vec[w] = val
    return [vec.get(w, 0.0) for w in list(vec.keys())[:256]]


def _cosine_sim(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    import math
    min_len = min(len(a), len(b))
    a, b = a[:min_len], b[:min_len]
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _chunk_text(text: str, filepath: str) -> list[dict]:
    words = text.split()
    chunks = []
    for i in range(0, len(words), CHUNK_SIZE - CHUNK_OVERLAP):
        chunk_words = words[i:i + CHUNK_SIZE]
        chunk_text = " ".join(chunk_words)
        if chunk_text.strip():
            chunks.append({
                "text": chunk_text,
                "source": filepath,
                "embedding": _simple_embed(chunk_text),
            })
    return chunks


def index_file(filepath: str) -> bool:
    path = Path(filepath)
    if not path.exists() or not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        chunks = _chunk_text(text, str(path))
        with _index_lock:
            _index.extend(chunks)
            _save_index()
        return True
    except Exception as e:
        print(f"[RAG] Failed to index {filepath}: {e}")
        return False


def index_directory(dirpath: str, pattern: str = "*.txt,*.md,*.py,*.json,*.csv,*.yaml,*.yml,*.ini,*.cfg") -> int:
    patterns = pattern.split(",")
    path = Path(dirpath)
    count = 0
    for p in patterns:
        for f in path.rglob(p.strip()):
            if f.is_file():
                try:
                    if index_file(str(f)):
                        count += 1
                except Exception:
                    pass
    return count


def search(query: str, top_k: int = 3) -> list[dict]:
    if not _index:
        _load_index()
    if not _index:
        return []
    query_emb = _simple_embed(query)
    scored = []
    for chunk in _index:
        sim = _cosine_sim(query_emb, chunk.get("embedding", []))
        scored.append((sim, chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    results = []
    for sim, chunk in scored[:top_k]:
        results.append({
            "text": chunk["text"][:500],
            "source": chunk["source"],
            "score": round(sim, 3),
        })
    return results


def format_rag_context(query: str) -> str:
    results = search(query)
    if not results:
        return ""
    lines = ["[KNOWLEDGE BASE RESULTS]"]
    for r in results:
        lines.append(f"  From {r['source']} (score: {r['score']}):")
        lines.append(f"    {r['text']}")
    return "\n".join(lines)


def _save_index():
    INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
    to_save = []
    for chunk in _index:
        to_save.append({k: v for k, v in chunk.items() if k != "embedding"})
    data = {
        "chunks": to_save,
        "embeddings": [c.get("embedding", []) for c in _index],
    }
    try:
        INDEX_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print(f"[RAG] Save failed: {e}")


def _load_index():
    global _index
    if not INDEX_FILE.exists():
        _index = []
        return
    try:
        data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
        chunks = data.get("chunks", [])
        embs = data.get("embeddings", [])
        _index = []
        for i, c in enumerate(chunks):
            c["embedding"] = embs[i] if i < len(embs) else []
            _index.append(c)
        pass
    except Exception as e:
        print(f"[RAG] Load failed: {e}")
        _index = []
