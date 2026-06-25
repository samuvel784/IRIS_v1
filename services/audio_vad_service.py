import numpy as np
from scipy import signal
import threading


class AudioVadService:
    """Energy-based VAD with noise reduction and clarity gate."""

    def __init__(self, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.chunk_duration_s = 1024 / sample_rate

        # VAD thresholds (tune for environment)
        self.speech_rms_threshold = 350
        self.silence_rms_threshold = 180
        self.speech_frames_needed = max(1, int(0.200 / self.chunk_duration_s))  # ~200ms
        self.silence_frames_needed = max(1, int(0.600 / self.chunk_duration_s))  # ~600ms
        self.min_speech_frames = max(1, int(0.250 / self.chunk_duration_s))  # reject <250ms

        # Adaptive threshold
        self._noise_floor = 0
        self._noise_samples = []
        self._noise_lock = threading.Lock()

        # State
        self._state = "idle"
        self._speech_count = 0
        self._silence_count = 0
        self._total_speech_frames = 0
        self._speech_ended_flag = False
        self._clear_flag = False

        # High-pass filter (remove fan/AC rumble below 80Hz)
        nyquist = sample_rate / 2
        self._b, self._a = signal.butter(4, 80 / nyquist, btype="high")

    def reset(self):
        self._state = "idle"
        self._speech_count = 0
        self._silence_count = 0
        self._total_speech_frames = 0
        self._speech_ended_flag = False
        self._clear_flag = False

    def _rms(self, data: np.ndarray) -> float:
        return float(np.sqrt(np.mean(data.astype(np.float64) ** 2)))

    def _highpass(self, data: np.ndarray) -> np.ndarray:
        return signal.filtfilt(self._b, self._a, data).astype(np.int16)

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
        """Process one audio chunk through VAD + noise reduction.
        Returns dict with keys:
          send       - whether to send this chunk to Gemini
          audio      - processed audio bytes (noise-reduced)
          state      - current VAD state
        """
        data = np.frombuffer(audio_bytes, dtype=np.int16).copy()
        rms = self._rms(data)

        filtered = self._highpass(data)
        processed_bytes = filtered.tobytes()

        is_speech = rms > self.speech_rms_threshold
        is_silence = rms < self.silence_rms_threshold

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
