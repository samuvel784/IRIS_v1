import threading
import time
import io
import base64
from pathlib import Path

try:
    import cv2
    _CV2_OK = True
except ImportError:
    _CV2_OK = False

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_pipeline = None
_pipeline_lock = threading.Lock()


class VisionPipeline:
    def __init__(self):
        self._grounding_model = None
        self._grounding_available = False
        self._model_lock = threading.Lock()
        self._screen_cache = None
        self._cache_lock = threading.Lock()
        self._last_capture_time = 0

    def load_grounding_model(self):
        with self._model_lock:
            if self._grounding_available:
                return True
        try:
            from transformers import pipeline as hf_pipeline
            model_name = "microsoft/Florence-2-base"
            self._grounding_model = hf_pipeline(
                "image-to-text",
                model=model_name,
                device=-1,
            )
            with self._model_lock:
                self._grounding_available = True
            return True
        except ImportError:
            return False
        except Exception as e:
            print(f"[VisionPipeline] Grounding model load failed: {e}")
            return False

    def locate(self, description: str, image_bytes: bytes | None = None) -> dict:
        if not self._grounding_available:
            loaded = self.load_grounding_model()
            if not loaded:
                return {"found": False, "error": "Grounding model not available"}

        if image_bytes is None:
            image_bytes = self._capture_screen()
            if image_bytes is None:
                return {"found": False, "error": "Could not capture screen"}

        try:
            image = self._bytes_to_pil(image_bytes)
            prompt = f"<OD>{description}"
            result = self._grounding_model(image, prompt=prompt)
            return self._parse_od_result(result, description)
        except Exception as e:
            return {"found": False, "error": str(e)}

    def locate_on_screen(self, description: str) -> dict:
        image_bytes = self._capture_screen()
        if image_bytes is None:
            return {"found": False, "error": "Could not capture screen"}
        return self.locate(description, image_bytes)

    def query_camera(self, description: str, camera_index: int = 0) -> dict:
        if not _CV2_OK:
            return {"found": False, "error": "OpenCV not available"}
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            return {"found": False, "error": "Camera could not be opened"}
        for _ in range(10):
            cap.read()
        ret, frame = cap.read()
        cap.release()
        if not ret or frame is None:
            return {"found": False, "error": "Could not capture camera frame"}
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 55])
        image_bytes = buf.tobytes()
        return self.locate(description, image_bytes)

    def get_screen_context(self) -> dict:
        now = time.time()
        if self._screen_cache and now - self._last_capture_time < 2.0:
            with self._cache_lock:
                return dict(self._screen_cache)

        image_bytes = self._capture_screen()
        if image_bytes is None:
            return {"captured": False}

        with self._cache_lock:
            self._screen_cache = {
                "captured": True,
                "timestamp": now,
                "width": 0,
                "height": 0,
            }
            self._last_capture_time = now
        return dict(self._screen_cache)

    def _capture_screen(self) -> bytes | None:
        try:
            import mss
            import mss.tools
            with mss.mss() as sct:
                shot = sct.grab(sct.monitors[1])
                png_bytes = mss.tools.to_png(shot.rgb, shot.size)
            try:
                import PIL.Image
                img = PIL.Image.open(io.BytesIO(png_bytes)).convert("RGB")
                img.thumbnail([640, 360], PIL.Image.BILINEAR)
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=55, optimize=False)
                return buf.getvalue()
            except ImportError:
                return png_bytes
        except Exception:
            return None

    def _bytes_to_pil(self, image_bytes: bytes):
        import PIL.Image
        return PIL.Image.open(io.BytesIO(image_bytes))

    def _parse_od_result(self, result, description: str) -> dict:
        try:
            text = ""
            if isinstance(result, list) and len(result) > 0:
                item = result[0]
                if isinstance(item, dict) and "generated_text" in item:
                    text = item["generated_text"]
                elif hasattr(item, "get"):
                    text = item.get("generated_text", str(item))

            import re
            bboxes = re.findall(r'<loc_(\d+)><loc_(\d+)><loc_(\d+)><loc_(\d+)>', text)
            labels = re.findall(r'<label>([^<]+)</label>', text)

            detections = []
            for i, bbox in enumerate(bboxes):
                x1, y1, x2, y2 = [int(v) / 1000.0 for v in bbox]
                label = labels[i] if i < len(labels) else description
                detections.append({
                    "label": label,
                    "confidence": 0.85,
                    "bbox_normalized": [x1, y1, x2, y2],
                    "bbox_pixels": None,
                })

            if not detections:
                return {
                    "found": False,
                    "query": description,
                    "raw": text[:200],
                }

            return {
                "found": True,
                "query": description,
                "detections": detections,
                "count": len(detections),
                "top": detections[0],
            }
        except Exception as e:
            return {"found": False, "error": str(e), "query": description}


def get_pipeline() -> VisionPipeline:
    global _pipeline
    with _pipeline_lock:
        if _pipeline is None:
            _pipeline = VisionPipeline()
        return _pipeline


def locate(description: str, image_bytes: bytes | None = None) -> dict:
    p = get_pipeline()
    return p.locate(description, image_bytes)


def locate_on_screen(description: str) -> dict:
    p = get_pipeline()
    return p.locate_on_screen(description)


def query_camera(description: str, camera_index: int = 0) -> dict:
    p = get_pipeline()
    return p.query_camera(description, camera_index)


def get_screen_context() -> dict:
    p = get_pipeline()
    return p.get_screen_context()
