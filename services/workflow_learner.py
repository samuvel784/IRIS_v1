import json
import re
import threading
import time
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PATTERNS_PATH = DATA_DIR / "workflow_patterns.json"
LEARNED_PATH = DATA_DIR / "learned_workflows.json"
LOCK = threading.Lock()

_MAX_PATTERNS = 100
_TRAINING_WINDOW = 50  # interactions to check for patterns


# ---------------------------------------------------------------------------
# Pattern storage
# ---------------------------------------------------------------------------

def _load_patterns() -> dict:
    if not PATTERNS_PATH.exists():
        return {"sequences": [], "frequencies": {}, "last_updated": ""}
    try:
        return json.loads(PATTERNS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, Exception):
        return {"sequences": [], "frequencies": {}, "last_updated": ""}


def _save_patterns(data: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PATTERNS_PATH.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Command + intent pattern recognition
# ---------------------------------------------------------------------------

def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower().strip())


def _extract_keywords(text: str) -> list[str]:
    stopwords = {
        "the", "a", "an", "is", "are", "was", "were", "to", "of", "in",
        "for", "on", "and", "or", "but", "with", "at", "by", "from", "do",
        "did", "does", "can", "could", "will", "would", "should", "may",
        "might", "need", "want", "please", "just", "like", "that", "this",
        "it", "be", "been", "being", "have", "has", "had", "not", "no",
        "up", "out", "off", "over", "all", "also", "very", "too",
        "i", "you", "me", "my", "we", "our", "us", "your", "its", "his",
        "her", "they", "them", "their",
    }
    cleaned = _normalize(text)
    words = [w for w in cleaned.split() if w not in stopwords and len(w) > 2]
    return words


def _extract_intent(user_text: str, tool_name: str | None) -> str:
    keywords = _extract_keywords(user_text)
    if not keywords:
        return "general"
    if tool_name:
        return f"{tool_name}:{' '.join(keywords[:3])}"
    return " ".join(keywords[:3])


# ---------------------------------------------------------------------------
# Online learning – observe each interaction
# ---------------------------------------------------------------------------

def observe_interaction(user_text: str, tool_names: list[str]):
    with LOCK:
        data = _load_patterns()
        sequences = data.get("sequences", [])
        freqs = data.get("frequencies", {})

        intent = _extract_intent(user_text, tool_names[0] if tool_names else None)
        sequences.append(intent)
        if len(sequences) > _TRAINING_WINDOW:
            sequences = sequences[-_TRAINING_WINDOW:]

        # Track tool co-occurrence patterns
        if len(tool_names) >= 2:
            pair_key = " -> ".join(tool_names[:3])
            freqs[pair_key] = freqs.get(pair_key, 0) + 1

        # Track intent -> tool mappings
        if tool_names:
            mapping_key = f"intent:{intent} -> tool:{tool_names[0]}"
            freqs[mapping_key] = freqs.get(mapping_key, 0) + 1

        # Trim
        if len(freqs) > _MAX_PATTERNS:
            sorted_items = sorted(freqs.items(), key=lambda x: -x[1])
            freqs = dict(sorted_items[:_MAX_PATTERNS])

        data["sequences"] = sequences
        data["frequencies"] = freqs
        data["last_updated"] = datetime.now().isoformat()
        _save_patterns(data)


# ---------------------------------------------------------------------------
# Pattern detection
# ---------------------------------------------------------------------------

def detect_patterns() -> list[dict]:
    """Return learned workflow suggestions."""
    with LOCK:
        data = _load_patterns()
    freqs = data.get("frequencies", {})
    sequences = data.get("sequences", [])
    suggestions = []

    # Frequent tool chains
    tool_chains = Counter()
    for key, count in freqs.items():
        if " -> " in key and not key.startswith("intent:"):
            tool_chains[key] = count
    for chain, count in tool_chains.most_common(5):
        if count >= 2:
            suggestions.append({
                "type": "tool_chain",
                "pattern": chain,
                "frequency": count,
                "suggestion": f"I notice you often use: {chain}",
            })

    # Frequent intent patterns
    intent_patterns = Counter()
    for key, count in freqs.items():
        if key.startswith("intent:"):
            intent_patterns[key] = count
    for mapping, count in intent_patterns.most_common(5):
        if count >= 3:
            suggestions.append({
                "type": "intent_pattern",
                "pattern": mapping,
                "frequency": count,
                "suggestion": f"You frequently ask about: {mapping}",
            })

    # Repeated sequences
    if len(sequences) >= 4:
        from collections import Counter as SeqCounter
        ngrams = Counter()
        for n in [2, 3]:
            for i in range(len(sequences) - n + 1):
                ngram = tuple(sequences[i:i + n])
                ngrams[ngram] += 1
        for ngram, count in ngrams.most_common(3):
            if count >= 2 and len(ngram) >= 2:
                suggestions.append({
                    "type": "repeated_sequence",
                    "pattern": " -> ".join(ngram),
                    "frequency": count,
                    "suggestion": f"You often do this sequence: {' -> '.join(ngram)}",
                })

    return suggestions


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_workflow_context() -> str:
    """Returns a concise text block for the system prompt."""
    patterns = detect_patterns()
    if not patterns:
        return ""
    lines = ["[Learned Workflow Patterns]"]
    for p in patterns:
        lines.append(f"- {p['suggestion']} (freq: {p['frequency']})")
    return "\n".join(lines)


def learn_from_interaction(user_text: str, tool_names: list[str]):
    """Observe and learn from user interaction."""
    observe_interaction(user_text, tool_names)
