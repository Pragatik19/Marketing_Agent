from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


class TtsAgent:
    """
    Abstraction for text-to-speech (TTS) generation.

    In production, implement `generate_speech_to_file` with a real TTS provider
    (e.g., Google Cloud TTS, ElevenLabs, etc.). The stubbed implementation
    simply writes a short WAV header with silence so downstream video logic
    can be exercised without external APIs.
    """

    def __init__(self, base_tmp_dir: Path) -> None:
        self.base_tmp_dir = base_tmp_dir
        self.provider_name = os.getenv("TTS_PROVIDER", "stub-tts")
        self.api_key: Optional[str] = os.getenv("TTS_API_KEY")

    async def generate_speech_to_file(self, text: str) -> Path:
        """
        Generate speech audio for `text` and return the created WAV file path.

        Real implementations should:
        - Call the chosen TTS API
        - Save the binary audio payload to a WAV file under `self.base_tmp_dir`
        - Return the `Path` to that file
        """
        safe_stem = "tts_" + str(abs(hash(text)))  # deterministic for the same text
        out_path = self.base_tmp_dir / f"{safe_stem}.wav"

        if self.api_key is None:
            # Write a tiny silent WAV placeholder (1s of silence at 16-bit, 16kHz).
            # This is not high-quality audio but is sufficient for local dev.
            import wave
            import struct

            framerate = 16_000
            duration_seconds = 1
            n_frames = framerate * duration_seconds

            with wave.open(str(out_path), "w") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(framerate)
                silence_frame = struct.pack("<h", 0)
                for _ in range(n_frames):
                    wav_file.writeframesraw(silence_frame)

            return out_path

        # Placeholder for a real implementation:
        #
        # 1. Call your TTS provider with `text`
        # 2. Write the returned audio bytes to out_path
        # 3. Return out_path
        #
        # For now, we keep stub behavior even when an API key exists.
        if not out_path.exists():
            out_path.write_bytes(b"")  # empty file as a last-resort stub

        return out_path

