"""
test_audio.py — Speaker output test and microphone input level monitoring.

Key fixes vs previous:
- play_test_tone() now accepts a sounddevice device INDEX (int) instead of
  a device name string, so we never fail to find the device.
- Falls back to winsound.Beep if sounddevice fails for any reason.
- MicLevelMonitor accepts a device index directly.
"""
from __future__ import annotations

from typing import Callable, Optional
import numpy as np
import sounddevice as sd


# ─── Speaker test ──────────────────────────────────────────────────────────────

def play_test_tone(
    frequency: float = 440.0,
    duration:  float = 2.0,
    volume:    float = 0.7,
    device_index: Optional[int] = None,   # sounddevice device index; None = default
) -> None:
    """
    Play a sine-wave test tone on the specified sounddevice output device.
    Blocking — call from a QThread to avoid freezing the UI.
    Falls back to winsound.Beep if sounddevice fails.
    """
    try:
        sample_rate = 44100
        t    = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        fade = int(sample_rate * 0.03)
        wave = (volume * np.sin(2 * np.pi * frequency * t)).astype(np.float32)
        if len(wave) > fade * 2:
            wave[:fade]  *= np.linspace(0, 1, fade, dtype=np.float32)
            wave[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)

        kw: dict = {}
        if device_index is not None and device_index >= 0:
            kw["device"] = device_index

        sd.play(wave, sample_rate, **kw)
        sd.wait()
    except Exception as e:
        print(f"[TestAudio] sounddevice failed ({e}), falling back to winsound")
        _beep_fallback(int(frequency), int(duration * 1000))


def _beep_fallback(freq_hz: int, duration_ms: int) -> None:
    """winsound.Beep always plays on the default Windows output — reliable fallback."""
    try:
        import winsound
        freq_hz = max(37, min(32767, freq_hz))  # winsound range
        winsound.Beep(freq_hz, duration_ms)
    except Exception as e:
        print(f"[TestAudio] winsound.Beep also failed: {e}")


# ─── Mic level monitor ─────────────────────────────────────────────────────────

class MicLevelMonitor:
    """
    Opens a microphone input stream and continuously reports the RMS level
    (0.0 – 1.0) via a callback on the sounddevice thread.
    """

    def __init__(
        self,
        device_index: Optional[int] = None,   # sounddevice device index
        callback: Optional[Callable[[float], None]] = None,
        block_size: int = 1024,
    ):
        self._device_index = device_index
        self._callback     = callback
        self._block_size   = block_size
        self._stream: Optional[sd.InputStream] = None
        self._running      = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        kw: dict = {
            "channels":  1,
            "blocksize": self._block_size,
            "dtype":     "float32",
            "callback":  self._audio_callback,
        }
        if self._device_index is not None and self._device_index >= 0:
            kw["device"] = self._device_index
        try:
            self._stream = sd.InputStream(**kw)
            self._stream.start()
        except Exception as e:
            print(f"[MicLevelMonitor] Could not open input stream: {e}")
            self._running = False

    def stop(self) -> None:
        self._running = False
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def _audio_callback(self, indata, frames, time, status):
        if not self._running:
            return
        rms   = float(np.sqrt(np.mean(indata ** 2)))
        level = min(1.0, rms * 6.0)   # scale: typical speech is ~0.01–0.3
        if self._callback:
            try:
                self._callback(level)
            except Exception:
                pass
