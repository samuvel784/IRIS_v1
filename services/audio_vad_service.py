import json
import numpy as np
from scipy import signal
import threading
from pathlib import Path


def _load_noise_config() -> str:
    try:
        p = Path(__file__).resolve().parent.parent / "config" / "api_keys.json"
        if p.exists():
            cfg = json.loads(p.read_text(encoding="utf-8"))
            return cfg.get("noise_reduction", "light")
    except Exception:
        pass
    return "light"


class AudioVadService:
    """Energy-based VAD with adaptive thresholds, noise gate, and bandpass filter."""

    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.chunk_duration_s = 1024 / sample_rate
        self._mode = _load_noise_config()

        # VAD thresholds (base values — dynamically adjusted via noise floor)
        self.speech_rms_threshold = 350
        self.silence_rms_threshold = 180

        # Frame requirements based on noise reduction mode
        mode_params = {
            "off": {"activate_ms": 200, "hangover_ms": 600, "min_ms": 250},
            "light": {"activate_ms": 250, "hangover_ms": 600, "min_ms": 250},
            "medium": {"activate_ms": 350, "hangover_ms": 800, "min_ms": 300},
            "aggressive": {"activate_ms": 500, "hangover_ms": 1000, "min_ms": 400},
        }
        params = mode_params.get(self._mode, mode_params["light"])
        self.speech_frames_needed = max(1, int(params["activate_ms"] / 1000 / self.chunk_duration_s))
        self.silence_frames_needed = max(1, int(params["hangover_ms"] / 1000 / self.chunk_duration_s))
        self.min_speech_frames = max(1, int(params["min_ms"] / 1000 / self.chunk_duration_s))

        # Adaptive threshold state
        self._noise_floor = 0
        self._noise_samples = []
        self._noise_lock = threading.Lock()

        # State machine
        self._state = "idle"
        self._speech_count = 0
        self._silence_count = 0
        self._total_speech_frames = 0
        self._speech_ended_flag = False
        self._clear_flag = False

        # Bandpass filter: 80Hz – 4000Hz (preserves speech, cuts rumble + hiss)
        nyquist = sample_rate / 2
        self._bp_b, self._bp_a = signal.butter(4, [80 / nyquist, 4000 / nyquist], btype="band")

    def _get_dynamic_thresholds(self) -> tuple[float, float]:
        with self._noise_lock:
            floor = self._noise_floor
        if floor > 0:
            speech = max(self.speech_rms_threshold, floor * 2.5)
            silence = max(self.silence_rms_threshold, floor * 1.5)
        else:
            speech = self.speech_rms_threshold
            silence = self.silence_rms_threshold
        return speech, silence

    def reset(self):
        self._state = "idle"
        self._speech_count = 0
        self._silence_count = 0
        self._total_speech_frames = 0
        self._speech_ended_flag = False
        self._clear_flag = False

    def _rms(self, data: np.ndarray) -> float:
        return float(np.sqrt(np.mean(data.astype(np.float64) ** 2)))

    def _bandpass(self, data: np.ndarray) -> np.ndarray:
        return signal.filtfilt(self._bp_b, self._bp_a, data).astype(np.int16)

    def _noise_gate(self, data: np.ndarray, threshold: float) -> np.ndarray:
        gated = data.copy()
        mask = np.abs(gated.astype(np.int32)) < threshold
        gated[mask] = (gated[mask].astype(np.float64) * 0.3).astype(np.int16)
        return gated

    def speech_ended(self) -> bool:
        val = self._speech_ended_flag
        self._speech_ended_flag = False
        return val

    @property
    def is_speaking(self) -> bool:
        return self._state == "speech"

    @property
    def clear(self) -> bool:
        return self._clear_flag

    def update_noise_floor(self, data: np.ndarray):
        rms = self._rms(data)
        with self._noise_lock:
            self._noise_samples.append(rms)
            if len(self._noise_samples) > 30:
                self._noise_samples.pop(0)
            self._noise_floor = float(np.median(self._noise_samples)) * 1.5

    def process_chunk(self, audio_bytes: bytes) -> dict:
        data = np.frombuffer(audio_bytes, dtype=np.int16).copy()

        filtered = self._bandpass(data)

        speech_th, silence_th = self._get_dynamic_thresholds()

        if self._mode != "off" and self._noise_floor > 0:
            gate_th = int(self._noise_floor * 1.2)
            filtered = self._noise_gate(filtered, gate_th)

        processed_bytes = filtered.tobytes()

        rms = self._rms(filtered)
        is_speech = rms > speech_th
        is_silence = rms < silence_th

        if self._state == "idle":
            if is_speech:
                self._speech_count += 1
                if self._speech_count >= self.speech_frames_needed:
                    self._state = "speech"
                    self._total_speech_frames = 1
                    self._speech_count = 0
                    self._clear_flag = True
                    return {"send": True, "audio": processed_bytes, "state": "speech"}
            else:
                self._speech_count = 0
                self.update_noise_floor(data)
            self._clear_flag = False
            return {"send": False, "audio": processed_bytes, "state": "idle"}

        if self._state == "speech":
            if is_silence:
                self._silence_count += 1
                if self._silence_count >= self.silence_frames_needed:
                    self._state = "idle"
                    self._silence_count = 0
                    clear = self._total_speech_frames >= self.min_speech_frames
                    self._clear_flag = clear
                    self._speech_ended_flag = True
                    self._total_speech_frames = 0
                    self.update_noise_floor(data)
                    return {"send": False, "audio": processed_bytes, "state": "idle", "speech_ended": True, "clear": clear}
            else:
                self._silence_count = 0
                self._total_speech_frames += 1
            return {"send": True, "audio": processed_bytes, "state": "speech"}

        return {"send": False, "audio": processed_bytes, "state": self._state}
