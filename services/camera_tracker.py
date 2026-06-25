import threading
import time
import cv2
import numpy as np
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

_tracker = None
_tracker_lock = threading.Lock()


class CameraTracker:
    def __init__(self):
        self._thread: threading.Thread | None = None
        self._running = False
        self._camera_index = 0
        self._cap: cv2.VideoCapture | None = None

        self._latest_frame = None
        self._latest_hand_landmarks = None
        self._latest_finger_count = 0
        self._hand_confidence = 0.0
        self._latest_objects: list[dict] = []
        self._motion_detected = False
        self._last_motion_time = 0.0

        self._mp_hands = None
        self._mp_draw = None
        self._hands = None
        self._yolo_model = None
        self._yolo_available = False
        self._bg_subtractor = None

        self._frame_lock = threading.Lock()
        self._result_lock = threading.Lock()

    def _get_camera_index(self) -> int:
        try:
            from services.secure_config import load_config
            cfg = load_config()
            if "camera_index" in cfg:
                return int(cfg["camera_index"])
        except Exception:
            pass
        return 0

    def start(self):
        with self._tracker_lock:
            if self._running:
                return
            self._running = True
            self._camera_index = self._get_camera_index()
            self._thread = threading.Thread(target=self._run, daemon=True, name="CameraTracker")
            self._thread.start()

    def stop(self):
        with self._tracker_lock:
            self._running = False
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def _init_mediapipe(self):
        try:
            import mediapipe as mp
            self._mp_hands = mp.solutions.hands
            self._mp_draw = mp.solutions.drawing_utils
            self._hands = self._mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=2,
                min_detection_confidence=0.7,
                min_tracking_confidence=0.5,
            )
            pass
        except ImportError:
            pass

    def _init_yolo(self):
        import sys
        try:
            from ultralytics import YOLO
            model_path = DATA_DIR / "yolov8n.pt"
            if not model_path.exists():
                self._yolo_model = YOLO("yolov8n.pt")
                self._yolo_model.export(format="onnx")
                self._yolo_model = YOLO("yolov8n.pt")
            else:
                self._yolo_model = YOLO(str(model_path))
            self._yolo_available = True
        except ImportError:
            pass
        except Exception as e:
            print(f"[CameraTracker] YOLO init error: {e}")

    def _run(self):
        self._cap = cv2.VideoCapture(self._camera_index, cv2.CAP_DSHOW)
        if not self._cap or not self._cap.isOpened():
            print("[CameraTracker] Cannot open camera")
            self._running = False
            return

        self._init_mediapipe()
        self._init_yolo()
        self._bg_subtractor = cv2.createBackgroundSubtractorMOG2()

        frame_count = 0
        while self._running:
            ret, frame = self._cap.read()
            if not ret or frame is None:
                time.sleep(0.03)
                continue

            with self._frame_lock:
                self._latest_frame = frame.copy() if frame is not None else None

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Motion detection every frame
            fg_mask = self._bg_subtractor.apply(frame)
            motion_pixels = cv2.countNonZero(fg_mask)
            if motion_pixels > 500:
                self._motion_detected = True
                self._last_motion_time = time.time()
            else:
                if time.time() - self._last_motion_time > 2.0:
                    self._motion_detected = False

            # Hand tracking every 3 frames
            if self._hands and frame_count % 3 == 0:
                results = self._hands.process(rgb)
                with self._result_lock:
                    if results.multi_hand_landmarks:
                        self._latest_hand_landmarks = results.multi_hand_landmarks
                        lm = results.multi_hand_landmarks[0]
                        h, w, _ = frame.shape
                        wrist = lm.landmark[0]
                        tips = [4, 8, 12, 16, 20]
                        count = 0
                        for tip_id in tips:
                            tip = lm.landmark[tip_id]
                            if tip_id == 4:
                                thumb_tip = tip
                                thumb_ip = lm.landmark[3]
                                if thumb_tip.x < thumb_ip.x:
                                    count += 1
                            elif tip.y < lm.landmark[tip_id - 2].y:
                                count += 1
                        self._latest_finger_count = count
                        self._hand_confidence = 1.0 if count > 0 else 0.0
                    else:
                        self._latest_hand_landmarks = None
                        self._latest_finger_count = 0
                        self._hand_confidence = 0.0

            # YOLO every 10 frames
            if self._yolo_available and frame_count % 10 == 0:
                results = self._yolo_model(frame, verbose=False)
                detections = []
                if results and len(results) > 0:
                    boxes = results[0].boxes
                    if boxes is not None:
                        for box in boxes:
                            cls_id = int(box.cls[0])
                            conf = float(box.conf[0])
                            label = self._yolo_model.names[cls_id] if hasattr(self._yolo_model, 'names') else str(cls_id)
                            x1, y1, x2, y2 = box.xyxy[0].tolist()
                            detections.append({
                                "label": label,
                                "confidence": round(conf, 2),
                                "bbox": [int(x1), int(y1), int(x2 - x1), int(y2 - y1)],
                            })
                with self._result_lock:
                    self._latest_objects = detections

            frame_count += 1
            time.sleep(0.01)

        if self._cap:
            self._cap.release()
            self._cap = None

    def get_state(self) -> dict:
        with self._result_lock:
            finger_count = self._latest_finger_count
            hand_conf = self._hand_confidence
            objects = list(self._latest_objects)
            motion = self._motion_detected
        return {
            "running": self._running,
            "fingers": finger_count,
            "hand_confidence": hand_conf,
            "hand_detected": finger_count > 0 or hand_conf > 0,
            "objects": objects,
            "motion_detected": motion,
            "object_count": len(objects),
            "object_labels": [o["label"] for o in objects],
        }


_tracker = None


def get_tracker() -> CameraTracker:
    global _tracker
    with _tracker_lock:
        if _tracker is None:
            _tracker = CameraTracker()
        return _tracker


def start_tracker():
    t = get_tracker()
    t.start()
    return t


def stop_tracker():
    t = get_tracker()
    t.stop()


def get_camera_state() -> dict:
    t = get_tracker()
    if not t._running:
        return {"running": False}
    return t.get_state()
