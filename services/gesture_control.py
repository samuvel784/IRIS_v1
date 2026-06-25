import threading
import time

_gesture_running = False
_last_gesture = ""
_gesture_lock = threading.Lock()
_on_gesture = None


def _detect_gesture(frame) -> str | None:
    try:
        import cv2
        import mediapipe as mp
        mp_hands = mp.solutions.hands
        hands = mp_hands.Hands(
            static_image_mode=True,
            max_num_hands=1,
            min_detection_confidence=0.7,
        )
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)
        if not results.multi_hand_landmarks:
            return None

        for hand_landmarks in results.multi_hand_landmarks:
            lm = hand_landmarks.landmark

            thumb_tip = lm[4]
            index_tip = lm[8]
            thumb_ip = lm[3]
            index_mcp = lm[5]

            distance = ((thumb_tip.x - index_tip.x) ** 2 +
                        (thumb_tip.y - index_tip.y) ** 2) ** 0.5
            if distance < 0.05:
                return "pinch"

            extended = 0
            for tip_id, pip_id in [(8, 6), (12, 10), (16, 14), (20, 18)]:
                if lm[tip_id].y < lm[pip_id].y:
                    extended += 1

            if extended >= 4:
                return "open_palm"
            elif extended == 2 and lm[8].y < lm[6].y and lm[12].y > lm[10].y:
                return "peace"
            elif extended == 1 and lm[8].y < lm[6].y:
                return "point"

        return None
    except Exception:
        return None


def _gesture_loop(camera_index: int = 0):
    import cv2
    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    if not cap.isOpened():
        return
    while _gesture_running:
        ret, frame = cap.read()
        if not ret:
            time.sleep(1)
            continue
        gesture = _detect_gesture(frame)
        with _gesture_lock:
            global _last_gesture
            if gesture and gesture != _last_gesture:
                _last_gesture = gesture
                if _on_gesture:
                    try:
                        _on_gesture(gesture)
                    except Exception:
                        pass
        time.sleep(0.3)
    cap.release()


def set_gesture_callback(callback):
    global _on_gesture
    _on_gesture = callback


def start_gesture_detection(camera_index: int = 0):
    global _gesture_running
    if _gesture_running:
        return
    _gesture_running = True
    t = threading.Thread(
        target=_gesture_loop,
        args=(camera_index,),
        daemon=True,
        name="GestureDetect",
    )
    t.start()


def stop_gesture_detection():
    global _gesture_running
    _gesture_running = False


def get_last_gesture() -> str:
    with _gesture_lock:
        return _last_gesture
