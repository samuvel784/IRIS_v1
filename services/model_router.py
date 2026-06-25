import re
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
