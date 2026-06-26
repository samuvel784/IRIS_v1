import threading
import logging

logger = logging.getLogger(__name__)


class EventType:
    AGENT_STARTED = "agent.started"
    AGENT_TEXT_CHUNK = "agent.text_chunk"
    AGENT_TOOL_CALL = "agent.tool_call"
    AGENT_STATUS = "agent.status"
    AGENT_FINISHED = "agent.finished"
    AGENT_ERROR = "agent.error"

    AI_CORE_STATE = "ai_core.state"
    LISTENER_STATE = "listener.state"

    SPEECH_STARTED = "speech.started"
    SPEECH_TEXT = "speech.text"
    SPEECH_ERROR = "speech.error"
    TTS_FINISHED = "tts.finished"

    SYSTEM_METRIC = "system.metric"
    NOTIFICATION = "notification.show"

    TASK_STARTED = "task.started"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"
    TASK_PROGRESS = "task.progress"
    TASK_PAUSED = "task.paused"
    TASK_RESUMED = "task.resumed"

    TOOL_STARTED = "tool.started"
    TOOL_COMPLETED = "tool.completed"
    TOOL_FAILED = "tool.failed"

    PLANNER_STARTED = "planner.started"
    PLANNER_COMPLETED = "planner.completed"

    MEMORY_UPDATED = "memory.updated"
    WORKFLOW_LEARNED = "workflow.learned"
    VERIFICATION_COMPLETED = "verification.completed"
    WORLD_UPDATED = "world.updated"

    ALL = [
        AGENT_STARTED, AGENT_TEXT_CHUNK, AGENT_TOOL_CALL,
        AGENT_STATUS, AGENT_FINISHED, AGENT_ERROR,
        AI_CORE_STATE, LISTENER_STATE,
        SPEECH_STARTED, SPEECH_TEXT, SPEECH_ERROR, TTS_FINISHED,
        SYSTEM_METRIC, NOTIFICATION,
        TASK_STARTED, TASK_COMPLETED, TASK_FAILED, TASK_PROGRESS, TASK_PAUSED, TASK_RESUMED,
        TOOL_STARTED, TOOL_COMPLETED, TOOL_FAILED,
        PLANNER_STARTED, PLANNER_COMPLETED,
        MEMORY_UPDATED, WORKFLOW_LEARNED, VERIFICATION_COMPLETED,
        WORLD_UPDATED,
    ]


class EventBus:
    def __init__(self):
        self._subscribers: dict[str, list[tuple[int, callable]]] = {}
        self._lock = threading.Lock()
        self._next_id = 0

    def subscribe(self, event_type: str, callback: callable) -> int:
        with self._lock:
            self._next_id += 1
            sid = self._next_id
            self._subscribers.setdefault(event_type, []).append((sid, callback))
        return sid

    def unsubscribe(self, sid: int):
        with self._lock:
            for event_type in list(self._subscribers):
                self._subscribers[event_type] = [
                    (s, c) for s, c in self._subscribers[event_type] if s != sid
                ]

    def publish(self, event_type: str, data=None):
        with self._lock:
            subs = list(self._subscribers.get(event_type, []))
        for sid, cb in subs:
            try:
                cb(event_type, data)
            except Exception as e:
                logger.error("EventBus callback error for %s: %s", event_type, e)

    def subscribe_all(self, callback: callable) -> int:
        sids = []
        for et in EventType.ALL:
            sids.append(self.subscribe(et, callback))
        return sids


_event_bus = EventBus()


def get_bus() -> EventBus:
    return _event_bus
