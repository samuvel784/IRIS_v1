import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Any


class TaskStatus(Enum):
    PENDING    = "pending"
    WAITING    = "waiting"
    RUNNING    = "running"
    PAUSED     = "paused"
    COMPLETED  = "completed"
    FAILED     = "failed"
    CANCELLED  = "cancelled"


class TaskPriority(Enum):
    LOW    = 3
    NORMAL = 2
    HIGH   = 1


@dataclass(order=True)
class Task:
    priority:           int
    created_at:         float   = field(compare=False)
    task_id:            str     = field(compare=False)
    goal:               str     = field(compare=False)
    status:             TaskStatus = field(compare=False, default=TaskStatus.PENDING)
    result:             Any        = field(compare=False, default=None)
    error:              str        = field(compare=False, default="")
    speak:              Any        = field(compare=False, default=None)
    on_complete:        Any        = field(compare=False, default=None)
    cancel_flag:        threading.Event = field(compare=False, default_factory=threading.Event)
    progress_callback:  Any = field(compare=False, default=None)

    dependencies:       list[str] = field(compare=False, default_factory=list)
    parent_id:          str | None = field(compare=False, default=None)
    estimated_duration: float = 0.0
    actual_duration:    float = 0.0
    started_at:         float = 0.0


def _publish(event_type: str, data: dict):
    try:
        from services.event_bus import EventType, get_bus as _get_bus
        bus = _get_bus()
        if bus:
            bus.publish(event_type, data)
    except Exception:
        pass


class TaskQueue:
    def __init__(self, max_concurrent: int = 1):
        self._queue:        list[Task]       = []
        self._lock:         threading.Lock   = threading.Lock()
        self._condition:    threading.Condition = threading.Condition(self._lock)
        self._tasks:        dict[str, Task]  = {}
        self._running:      bool             = False
        self._worker_thread: threading.Thread | None = None
        self._stop_event:   threading.Event  = threading.Event()
        self._max_concurrent = max_concurrent
        self._active_count   = 0
        self._executor       = None

    def _get_executor(self):
        if self._executor is None:
            from agent.executor import AgentExecutor
            self._executor = AgentExecutor()
        return self._executor

    def start(self) -> None:
        if self._running:
            return
        self._running     = True
        self._stop_event.clear()
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            daemon=True,
            name="AgentTaskQueue"
        )
        self._worker_thread.start()

    def stop(self) -> None:
        self._running = False
        self._stop_event.set()
        with self._condition:
            self._condition.notify_all()
        for task in list(self._tasks.values()):
            if task.status in (TaskStatus.PENDING, TaskStatus.WAITING, TaskStatus.PAUSED):
                task.cancel_flag.set()
                task.status = TaskStatus.CANCELLED
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=5)
            self._worker_thread = None

    def submit(
        self,
        goal:              str,
        priority:          TaskPriority          = TaskPriority.NORMAL,
        speak:             Callable | None       = None,
        on_complete:       Callable | None       = None,
        progress_callback: Callable | None       = None,
        dependencies:      list[str] | None      = None,
        parent_id:         str | None            = None,
    ) -> str:

        task_id = str(uuid.uuid4())[:8]
        deps = dependencies or []
        status = TaskStatus.WAITING if deps else TaskStatus.PENDING

        estimated = 0.0
        if deps:
            try:
                from services.confidence_tracker import get_avg_duration
                estimated = get_avg_duration(goal)
            except Exception:
                pass

        task = Task(
            priority          = priority.value,
            created_at        = time.time(),
            task_id           = task_id,
            goal              = goal,
            speak             = speak,
            on_complete       = on_complete,
            progress_callback = progress_callback,
            dependencies      = deps,
            parent_id         = parent_id,
            status            = status,
            estimated_duration = estimated,
        )

        with self._condition:
            self._queue.append(task)
            self._queue.sort(key=lambda t: (t.priority, t.created_at))
            self._tasks[task_id] = task
            self._publish_task_event("task.submitted", task)
            self._condition.notify()

        return task_id

    def pause(self, task_id: str) -> bool:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.status != TaskStatus.RUNNING:
                return False
            task.status = TaskStatus.PAUSED
            _publish("task.paused", {"task_id": task_id, "goal": task.goal[:60]})
            return True

    def resume(self, task_id: str) -> bool:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.status != TaskStatus.PAUSED:
                return False
            task.status = TaskStatus.PENDING
            _publish("task.resumed", {"task_id": task_id, "goal": task.goal[:60]})
            with self._condition:
                self._condition.notify()
            return True

    def cancel(self, task_id: str) -> bool:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return False
            if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                return False
            task.cancel_flag.set()
            task.status = TaskStatus.CANCELLED
            self._publish_task_event("task.cancelled", task)
            return True

    def cancel_all(self) -> int:
        count = 0
        with self._lock:
            for task in self._tasks.values():
                if task.status in (TaskStatus.PENDING, TaskStatus.WAITING):
                    task.cancel_flag.set()
                    task.status = TaskStatus.CANCELLED
                    count += 1
        return count

    def get_status(self, task_id: str) -> dict | None:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return None
            return {
                "task_id": task.task_id,
                "goal":    task.goal,
                "status":  task.status.value,
                "result":  task.result,
                "error":   task.error,
                "estimated_duration": task.estimated_duration,
                "actual_duration": task.actual_duration,
            }

    def get_all_statuses(self) -> list[dict]:
        with self._lock:
            return [
                {
                    "task_id": t.task_id,
                    "goal":    t.goal[:50],
                    "status":  t.status.value,
                }
                for t in self._tasks.values()
            ]

    def pending_count(self) -> int:
        with self._lock:
            return sum(1 for t in self._queue if t.status in (TaskStatus.PENDING, TaskStatus.WAITING))

    def is_running(self) -> bool:
        return self._running and self._worker_thread is not None and self._worker_thread.is_alive()

    def _publish_task_event(self, event_type: str, task: Task):
        _publish(event_type, {
            "task_id": task.task_id,
            "goal": task.goal[:100],
            "status": task.status.value,
            "estimated_duration": task.estimated_duration,
        })

    def _worker_loop(self) -> None:
        while self._running and not self._stop_event.is_set():
            task = None

            with self._condition:
                while self._running and not self._stop_event.is_set() and not self._next_task():
                    self._condition.wait(timeout=1.0)
                if not self._running or self._stop_event.is_set():
                    break
                task = self._next_task()
                if task:
                    task.status = TaskStatus.RUNNING
                    task.started_at = time.time()
                    self._active_count += 1
                    self._publish_task_event("task.started", task)
                    try:
                        self._queue.remove(task)
                    except ValueError:
                        pass

            if task:
                threading.Thread(
                    target=self._run_task,
                    args=(task,),
                    daemon=True,
                    name=f"AgentTask-{task.task_id}"
                ).start()

    def _next_task(self) -> Task | None:
        if self._active_count >= self._max_concurrent:
            return None
        for task in self._queue:
            if task.status == TaskStatus.PAUSED:
                continue
            if task.status == TaskStatus.PENDING and not task.cancel_flag.is_set():
                if not task.dependencies:
                    return task
                all_done = all(
                    self._tasks.get(dep_id) and
                    self._tasks[dep_id].status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED)
                    for dep_id in task.dependencies
                )
                if all_done:
                    return task
        return None

    def _run_task(self, task: Task) -> None:
        try:
            executor = self._get_executor()
            result = executor.execute(
                goal              = task.goal,
                speak             = task.speak,
                cancel_flag       = task.cancel_flag,
                progress_callback = task.progress_callback,
            )

            task.actual_duration = time.time() - task.started_at
            with self._lock:
                if task.cancel_flag.is_set():
                    task.status = TaskStatus.CANCELLED
                else:
                    task.status = TaskStatus.COMPLETED
                    task.result = result
                self._active_count -= 1

            if task.on_complete and not task.cancel_flag.is_set():
                try:
                    task.on_complete(task.task_id, result)
                except Exception as e:
                    print(f"[TaskQueue] [!] on_complete callback error: {e}")

            self._publish_task_event("task.completed", task)

        except Exception as e:
            task.actual_duration = time.time() - task.started_at
            with self._lock:
                task.status = TaskStatus.FAILED
                task.error  = str(e)
                self._active_count -= 1
            print(f"[TaskQueue] [FAIL] Failed: [{task.task_id}] {e}")
            self._publish_task_event("task.failed", task)

        with self._condition:
            self._condition.notify()

    def set_max_concurrent(self, n: int):
        with self._lock:
            self._max_concurrent = max(1, n)


_queue        = TaskQueue()
_queue_started = False
_queue_lock    = threading.Lock()


def get_queue() -> TaskQueue:
    global _queue_started
    with _queue_lock:
        if not _queue_started:
            _queue.start()
            _queue_started = True
    return _queue
