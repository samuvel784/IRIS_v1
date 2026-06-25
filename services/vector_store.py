import threading
import hashlib
import json
import re
from pathlib import Path
from typing import Optional

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CHROMA_DIR = DATA_DIR / "chroma_db"
FAISS_INDEX_PATH = DATA_DIR / "faiss_index.bin"
FAISS_META_PATH = DATA_DIR / "faiss_meta.json"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

_collection = None
_faiss_index = None
_faiss_texts: list[str] = []
_faiss_metas: list[dict] = []
_faiss_dirty = False
_collection_lock = threading.Lock()
_faiss_lock = threading.Lock()


def _check_deps():
    global _chroma_available, _faiss_available
    _chroma_available = False
    _faiss_available = False
    try:
        import chromadb
        _chroma_available = True
    except ImportError:
        pass
    try:
        import faiss
        _faiss_available = True
    except ImportError:
        pass


_chroma_available = False
_faiss_available = False
_check_deps()


# ---------------------------------------------------------------------------
# Embedding helper (same hash-based as legacy for consistency)
# ---------------------------------------------------------------------------

def _hash_embed(text: str, dim: int = 128) -> list[float]:
    h = hashlib.md5(text.encode()).hexdigest()
    seed = int(h[:8], 16)
    import random
    rng = random.Random(seed)
    vec = [rng.gauss(0, 1) for _ in range(dim)]
    norm = sum(v * v for v in vec) ** 0.5
    return [v / norm for v in vec]


def _make_faiss_embed(text: str) -> list[float]:
    return _hash_embed(text, dim=128)


# ---------------------------------------------------------------------------
# BM25 (pure-Python, no external dep)
# ---------------------------------------------------------------------------

class _BM25:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs: list[str] = []
        self.doc_metas: list[dict] = []
        self.avgdl = 0.0
        self.N = 0
        self.df: dict[str, int] = {}
        self.idf: dict[str, float] = {}
        self._built = False

    def index(self, texts: list[str], metas: list[dict]):
        self.docs = list(texts)
        self.doc_metas = list(metas)
        self.N = len(self.docs)
        total_len = 0
        from collections import Counter
        df: dict[str, int] = {}
        for doc in self.docs:
            tokens = doc.lower().split()
            total_len += len(tokens)
            for token in set(tokens):
                df[token] = df.get(token, 0) + 1
        self.df = df
        self.avgdl = total_len / self.N if self.N > 0 else 1.0
        self.idf = {}
        for token, freq in df.items():
            self.idf[token] = max(0.1, ((self.N - freq + 0.5) / (freq + 0.5) + 1.0))
        self._built = True

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not self._built or not self.N:
            return []
        query_tokens = query.lower().split()
        if not query_tokens:
            return []
        scores = []
        for i, doc in enumerate(self.docs):
            tokens = doc.lower().split()
            doc_len = len(tokens)
            score = 0.0
            for qt in query_tokens:
                if qt in self.idf:
                    tf = tokens.count(qt)
                    idf_val = self.idf[qt]
                    numerator = tf * (self.k1 + 1)
                    denominator = tf + self.k1 * (1 - self.b + self.b * doc_len / self.avgdl)
                    score += idf_val * numerator / denominator if denominator > 0 else 0
            scores.append((i, score))
        scores.sort(key=lambda x: -x[1])
        results = []
        for i, s in scores[:top_k]:
            if s > 0:
                results.append({
                    "text": self.docs[i][:500],
                    "source": self.doc_metas[i].get("source", "unknown"),
                    "score": round(s, 3),
                    "method": "bm25",
                })
        return results


_bm25 = _BM25()


# ---------------------------------------------------------------------------
# ChromaDB
# ---------------------------------------------------------------------------

def _get_collection():
    global _collection
    if _collection is not None:
        return _collection
    if not _chroma_available:
        return None
    with _collection_lock:
        if _collection is not None:
            return _collection
        import chromadb
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(str(CHROMA_DIR))
        _collection = client.get_or_create_collection(
            name="iris_knowledge",
            metadata={"hnsw:space": "cosine"},
        )
        return _collection


# ---------------------------------------------------------------------------
# FAISS
# ---------------------------------------------------------------------------

def _save_faiss():
    global _faiss_dirty
    if not _faiss_dirty:
        return
    try:
        import faiss
        import numpy as np
        if _faiss_index is not None and _faiss_texts:
            faiss.write_index(_faiss_index, str(FAISS_INDEX_PATH))
            with open(FAISS_META_PATH, "w", encoding="utf-8") as f:
                json.dump({"texts": _faiss_texts, "metas": _faiss_metas}, f)
            _faiss_dirty = False
    except Exception as e:
        print(f"[VectorStore] FAISS save error: {e}")


def _load_faiss():
    global _faiss_index, _faiss_texts, _faiss_metas, _faiss_dirty
    if _faiss_index is not None:
        return
    if not _faiss_available:
        return
    with _faiss_lock:
        if _faiss_index is not None:
            return
        try:
            import faiss
            import numpy as np
            if FAISS_INDEX_PATH.exists() and FAISS_META_PATH.exists():
                _faiss_index = faiss.read_index(str(FAISS_INDEX_PATH))
                with open(FAISS_META_PATH, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                _faiss_texts = meta.get("texts", [])
                _faiss_metas = meta.get("metas", [])
            else:
                dim = 128
                _faiss_index = faiss.IndexFlatIP(dim)
                _faiss_texts = []
                _faiss_metas = []
            _faiss_dirty = False
        except Exception as e:
            print(f"[VectorStore] FAISS load error: {e}")


def _faiss_add(texts: list[str], metas: list[dict]):
    global _faiss_index, _faiss_texts, _faiss_metas, _faiss_dirty
    if not _faiss_available:
        return
    _load_faiss()
    import numpy as np
    vecs = np.array([_make_faiss_embed(t) for t in texts], dtype=np.float32)
    _faiss_index.add(vecs)
    _faiss_texts.extend(texts)
    _faiss_metas.extend(metas)
    _faiss_dirty = True


def _faiss_search(query: str, top_k: int = 3) -> list[dict]:
    if not _faiss_available:
        return []
    _load_faiss()
    import numpy as np
    if _faiss_index is None or _faiss_index.ntotal == 0:
        return []
    vec = np.array([_make_faiss_embed(query)], dtype=np.float32)
    scores, indices = _faiss_index.search(vec, min(top_k, _faiss_index.ntotal))
    results = []
    for i, idx in enumerate(indices[0]):
        if 0 <= idx < len(_faiss_texts):
            results.append({
                "text": _faiss_texts[idx][:500],
                "source": _faiss_metas[idx].get("source", "unknown") if idx < len(_faiss_metas) else "unknown",
                "score": round(float(scores[0][i]), 3),
                "method": "vector",
            })
    return results


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def _chunk_text(text: str, filepath: str) -> list[dict]:
    words = text.split()
    chunks = []
    for i in range(0, len(words), CHUNK_SIZE - CHUNK_OVERLAP):
        chunk_words = words[i:i + CHUNK_SIZE]
        chunk_text = " ".join(chunk_words)
        if chunk_text.strip():
            doc_id = hashlib.md5(f"{filepath}:{i}".encode()).hexdigest()
            chunks.append({
                "id": doc_id,
                "text": chunk_text,
                "source": filepath,
            })
    return chunks


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def index_file(filepath: str) -> bool:
    path = Path(filepath)
    if not path.exists() or not path.is_file():
        return False

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        print(f"[VectorStore] Failed to read {filepath}: {e}")
        return False

    chunks = _chunk_text(text, str(path))
    if not chunks:
        return True

    texts = [c["text"] for c in chunks]
    metas = [{"source": c["source"]} for c in chunks]

    ok = False

    # ChromaDB
    col = _get_collection()
    if col is not None:
        try:
            ids = [c["id"] for c in chunks]
            col.add(documents=texts, metadatas=metas, ids=ids)
            ok = True
        except Exception as e:
            print(f"[VectorStore] ChromaDB index error: {e}")

    # FAISS
    if _faiss_available:
        try:
            _faiss_add(texts, metas)
            _save_faiss()
            ok = True
        except Exception as e:
            print(f"[VectorStore] FAISS index error: {e}")

    # BM25
    try:
        _bm25.index(_bm25.docs + texts, _bm25.doc_metas + metas)
        ok = True
    except Exception as e:
        print(f"[VectorStore] BM25 index error: {e}")

    return ok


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
    results = []

    # FAISS vector search
    try:
        vec_results = _faiss_search(query, top_k)
        results.extend(vec_results)
    except Exception as e:
        print(f"[VectorStore] FAISS search error: {e}")

    # ChromaDB search
    col = _get_collection()
    if col is not None:
        try:
            cr = col.query(query_texts=[query], n_results=top_k)
            if cr and cr.get("documents"):
                for i, doc_list in enumerate(cr["documents"]):
                    for j, doc in enumerate(doc_list):
                        metas = cr.get("metadatas", [[]])[i] if cr.get("metadatas") else {}
                        meta = metas[j] if isinstance(metas, list) and j < len(metas) else metas
                        score = cr.get("distances", [[]])[i][j] if cr.get("distances") else 0
                        results.append({
                            "text": doc[:500],
                            "source": (meta or {}).get("source", "unknown"),
                            "score": round(1.0 - score, 3),
                            "method": "chroma",
                        })
        except Exception as e:
            print(f"[VectorStore] ChromaDB search error: {e}")

    # BM25 keyword search
    try:
        bm25_results = _bm25.search(query, top_k)
        results.extend(bm25_results)
    except Exception as e:
        print(f"[VectorStore] BM25 search error: {e}")

    # Hybrid re-ranking: deduplicate and re-rank by combined score
    seen = set()
    deduped = []
    for r in results:
        key = r["text"][:100]
        if key not in seen:
            seen.add(key)
            deduped.append(r)
    deduped.sort(key=lambda x: -x["score"])

    return deduped[:top_k * 2]


def delete_file(filepath: str) -> bool:
    col = _get_collection()
    if col is not None:
        try:
            results = col.get(where={"source": filepath})
            if results and results.get("ids"):
                col.delete(ids=results["ids"])
        except Exception:
            pass
    return True


def count_documents() -> int:
    col = _get_collection()
    if col is not None:
        try:
            return col.count()
        except Exception:
            pass
    return len(_faiss_texts) if _faiss_available else 0
