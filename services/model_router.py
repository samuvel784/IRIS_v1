import json
import re
from dataclasses import dataclass, field
from enum import Enum


class TaskCategory(Enum):
    COMMAND = "command"
    CODING = "coding"
    VISION = "vision"
    MEMORY = "memory"
    KNOWLEDGE = "knowledge"


ROUTING_TABLE = {
    TaskCategory.COMMAND: {"primary": "local", "fallback": None},
    TaskCategory.CODING: {"primary": "gemini", "fallback": "openrouter"},
    TaskCategory.VISION: {"primary": "gemini", "fallback": "openrouter"},
    TaskCategory.MEMORY: {"primary": "local", "fallback": "gemini"},
    TaskCategory.KNOWLEDGE: {"primary": "gemini", "fallback": "openrouter"},
}


@dataclass
class IntentResult:
    category: TaskCategory = TaskCategory.KNOWLEDGE
    confidence: float = 0.0
    complexity: float = 0.5
    entities: dict = field(default_factory=dict)
    routing: str = "planner"
    fast_command: str | None = None
    requires_llm: bool = True
    original_text: str = ""


# ── Entity patterns for regex tier ────────────────────────────────────────

_ENTITY_PATTERNS = {
    "app_name": re.compile(
        r"\b(chrome|firefox|edge|spotify|vscode|vs\s?code|notepad|terminal|"
        r"cmd|powershell|explorer|calculator|calendar|outlook|slack|discord|"
        r"telegram|whatsapp|obsidian|notion|steam|epic|word|excel|powerpoint"
        r")\b", re.IGNORECASE
    ),
    "city": re.compile(
        r"\b(new\s+york|london|paris|tokyo|dubai|berlin|sydney|mumbai|"
        r"istanbul|singapore|hong\s*kong|los\s*angeles|chicago|"
        r"san\s*francisco|seattle|boston|toronto|melbourne)\b", re.IGNORECASE
    ),
    "number": re.compile(r"\b(\d+)\b"),
    "url": re.compile(
        r"https?://[^\s]+|www\.[^\s]+|[a-z0-9.-]+\.[a-z]{2,}(?:/[^\s]*)?",
        re.IGNORECASE,
    ),
    "time": re.compile(
        r"\b(\d{1,2}:\d{2}\s*(?:am|pm)?|\d{1,2}\s*(?:am|pm))\b", re.IGNORECASE
    ),
    "date": re.compile(
        r"\b(today|tomorrow|yesterday|next\s+\w+|last\s+\w+|"
        r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})\b", re.IGNORECASE
    ),
}

# ── Known app names for dict tier ─────────────────────────────────────────

_ENTITIES = {
    "vs code": "Visual Studio Code",
    "vscode": "Visual Studio Code",
    "calc": "Calculator",
    "fb": "Facebook",
    "ig": "Instagram",
    "yt": "YouTube",
    "twitch": "Twitch",
    "steam": "Steam",
    "epic": "Epic Games Launcher",
    "obsidian": "Obsidian",
    "notion": "Notion",
}


class RequestClassifier:
    COMMAND_PATTERNS = [
        re.compile(r"(?:open|launch|start|run)\s+(chrome|browser|edge|firefox)"),
        re.compile(r"(?:open|launch|start)\s+(vs\s?code|visual\s+studio|code|editor)"),
        re.compile(r"(?:open|launch|start)\s+(notepad|terminal|cmd|powershell|explorer)"),
        re.compile(r"(shutdown|restart|reboot|sleep|lock|sign\s?out|log\s?off)\s*(?:computer|pc|system)?$"),
        re.compile(r"volume\s+(up|down|increase|decrease|mute|unmute|max|min)"),
        re.compile(r"brightness\s+(up|down|increase|decrease|set|max|min)"),
        re.compile(r"(screenshot|screen\s?capture|print\s?screen)"),
        re.compile(r"(clipboard|copy|paste)\s*(?:to|from)?"),
        re.compile(r"(battery|ram|cpu|memory|disk|storage)\s*(?:status|usage|info|show)?"),
        re.compile(r"(system\s*status|how.*system|health|performance|status\s*report|^\s*status\s*$)"),
        re.compile(r"(open|show|go\s?to)\s+(downloads|desktop|documents|pictures|music|videos)"),
        re.compile(r"create\s+(folder|directory|file)\s"),
        re.compile(r"delete\s+(folder|directory|file)\s"),
        re.compile(r"(wifi|bluetooth|airplane)\s*(on|off|toggle|status)?"),
        re.compile(r"(silent|do\s?not\s?disturb|focus)\s*(mode|on|off)?"),
        re.compile(r"gaming\s+mode|game\s+mode|work\s+mode|coding\s+mode"),
        re.compile(r"(?:set|change|adjust)\s+(volume|brightness)\s+(?:to\s+)?(\d+)"),
    ]

    CODING_PATTERNS = [
        re.compile(r"(write|create|implement|build|develop|code|generate)\s+(a\s+)?(python|js|javascript|ts|typescript|html|css|cpp|c#|java|go|rust|sql|bash)"),
        re.compile(r"(debug|fix|refactor|optimize|review)\s+(?:\w+\s+)?(code|script|function|class|module|program)"),
        re.compile(r"(create|build|write|develop)\s+(an?\s+)?(api|app|application|cli|web\s*app|website|server|endpoint|microservice)"),
        re.compile(r"(flask|django|fastapi|express|react|vue|angular|node|next|nuxt|spring|rails|laravel)"),
        re.compile(r"(git|github|repo|repository|commit|push|pull|merge|branch)"),
        re.compile(r"(algorithm|data\s*structure|sort|search|graph|tree|dp|dynamic\s*programming)"),
        re.compile(r"(docker|container|kubernetes|k8s|deploy|ci/cd|pipeline)"),
        re.compile(r"(sql|query|database|orm|schema|migration|table|index)"),
        re.compile(r"(unit\s?test|integration\s?test|pytest|jest|mocha|chai|test\s?coverage)"),
        re.compile(r"(regex|regular\s?expression|pattern\s?matching)"),
        re.compile(r"(async|await|promise|callback|event\s?loop|concurrency|threading)"),
    ]

    VISION_PATTERNS = [
        re.compile(r"(analyze|describe|what|examine|look\s?at)\s+(this\s+)?(image|picture|photo|screenshot)"),
        re.compile(r"(read|extract|ocr)\s+(text|content)\s+from"),
        re.compile(r"(what|identify|recognize)\s+(can\s+you\s+see|in\s+this\s+image|is\s+in\s+this\s+picture)"),
    ]

    MEMORY_PATTERNS = [
        re.compile(r"(remember|save|store|note|record)\s+(that|this|the following)"),
        re.compile(r"(recall|retrieve|what\s+do\s+you\s+know|what\s+did\s+i\s+say|search\s+(memory|facts))"),
        re.compile(r"(forget|delete|remove|erase)\s+(that|the\s+fact|the\s+memory|this)"),
        re.compile(r"(what|who|where|when)\s+(is|are|was|were|do|does|did)\s+(my|your)"),
        re.compile(r"(introduce|who\s+are\s+you|what\s+can\s+you\s+do|capabilities)"),
    ]

    @classmethod
    def classify(cls, text: str) -> tuple[TaskCategory, float]:
        cleaned = text.strip().lower()

        for pat in cls.COMMAND_PATTERNS:
            if pat.search(cleaned):
                return (TaskCategory.COMMAND, 0.95)

        for pat in cls.MEMORY_PATTERNS:
            if pat.search(cleaned):
                return (TaskCategory.MEMORY, 0.90)

        for pat in cls.VISION_PATTERNS:
            if pat.search(cleaned):
                return (TaskCategory.VISION, 0.90)

        for pat in cls.CODING_PATTERNS:
            if pat.search(cleaned):
                return (TaskCategory.CODING, 0.95)

        return (TaskCategory.KNOWLEDGE, 0.60)


# ── Intent Engine ─────────────────────────────────────────────────────────

class IntentEngine:

    @staticmethod
    def _extract_by_regex(text: str) -> dict:
        entities = {}
        for key, pat in _ENTITY_PATTERNS.items():
            matches = pat.findall(text)
            if matches:
                values = [m.strip() for m in matches if m.strip()]
                if values:
                    entities[key] = values[0] if len(values) == 1 else values
        return entities

    @staticmethod
    def _resolve_entity_dict(entities: dict) -> dict:
        resolved = {}
        for key, val in entities.items():
            if key == "app_name":
                resolved[key] = _ENTITIES.get(val.lower(), val)
            else:
                resolved[key] = val
        return resolved

    @staticmethod
    def _extract_by_llm(text: str) -> dict:
        try:
            from google import genai
            from services.secure_config import load_config
            cfg = load_config()
            api_key = cfg.get("gemini_api_key", "")
            if not api_key:
                return {}
            client = genai.Client(api_key=api_key)
            prompt = (
                "Extract structured entities from this user request. "
                "Return ONLY valid JSON with keys: app_name, city, date, time, url, number, person, action. "
                f"Use null for missing values.\n\nText: {text[:300]}"
            )
            response = client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=prompt,
            )
            raw = response.text.strip()
            raw = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
            return json.loads(raw)
        except Exception:
            return {}

    @staticmethod
    def resolve(text: str) -> IntentResult:
        result = IntentResult(original_text=text)

        category, confidence = RequestClassifier.classify(text)
        result.category = category
        result.confidence = confidence

        entities = IntentEngine._extract_by_regex(text)
        if entities:
            entities = IntentEngine._resolve_entity_dict(entities)
            result.entities = entities
        elif confidence < 0.8:
            llm_entities = IntentEngine._extract_by_llm(text)
            if llm_entities:
                result.entities = {k: v for k, v in llm_entities.items() if v is not None}

        word_count = len(text.split())
        has_connectives = any(w in text.lower() for w in ["and", "then", "also", "plus", "after", "before"])
        result.complexity = min(1.0, (word_count / 20) * 0.5 + (0.3 if has_connectives else 0))

        if category == TaskCategory.COMMAND and confidence >= 0.95:
            try:
                from services.command_registry import resolve as cmd_resolve
                ok, cmd_result, cmd_desc = cmd_resolve(text)
                if ok:
                    result.routing = "fast_command"
                    result.fast_command = cmd_desc
                    result.requires_llm = False
                    return result
            except Exception:
                pass

        if confidence >= 0.85 and result.complexity < 0.4:
            result.routing = "direct_tool"
            result.requires_llm = False
        else:
            result.routing = "planner"
            result.requires_llm = True

        return result


class ModelSelector:
    @staticmethod
    def select(category: TaskCategory) -> str:
        entry = ROUTING_TABLE.get(category, ROUTING_TABLE[TaskCategory.KNOWLEDGE])
        return entry["primary"]

    @staticmethod
    def fallback(category: TaskCategory) -> str | None:
        entry = ROUTING_TABLE.get(category, ROUTING_TABLE[TaskCategory.KNOWLEDGE])
        return entry.get("fallback")

    @staticmethod
    def get_supported_categories() -> list[str]:
        return [c.value for c in TaskCategory]
