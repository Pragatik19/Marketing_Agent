from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from moviepy.editor import (  # type: ignore[import-untyped]
    AudioFileClip,
    ColorClip,
    CompositeVideoClip,
    ImageClip,
    concatenate_videoclips,
)


def _hex_to_rgb(color: str) -> Tuple[int, int, int]:
    color = color.lstrip("#")
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    if len(color) != 6:
        raise ValueError("Invalid hex color.")
    r = int(color[0:2], 16)
    g = int(color[2:4], 16)
    b = int(color[4:6], 16)
    return r, g, b


@dataclass
class SlideSpec:
    title: str
    speech: str
    audio_path: Path
    bg_color: Optional[str] = None
    bg_image_path: Optional[Path] = None


class VideoGenerator:
    """
    Helper to assemble a simple vertical slideshow-style video for reels.

    It expects that audio files have already been generated (one per slide).
    Each slide becomes a clip whose duration matches its audio track.
    """

    def __init__(self, slides: List[Dict[str, Any]], output_path: Path) -> None:
        self.slides_specs: List[SlideSpec] = []
        for slide in slides:
            self.slides_specs.append(
                SlideSpec(
                    title=str(slide.get("title", "")),
                    speech=str(slide.get("speech", "")),
                    audio_path=Path(slide["audio_path"]),
                    bg_color=slide.get("bg_color"),
                    bg_image_path=Path(slide["bg_image_path"]) if slide.get("bg_image_path") else None,
                )
            )
        self.output_path = output_path
        self.resolution = (1080, 1920)  # vertical video

    def build_video(self) -> Path:
        clips = []

        for spec in self.slides_specs:
            audio_clip = AudioFileClip(str(spec.audio_path))
            duration = audio_clip.duration

            if spec.bg_image_path and spec.bg_image_path.exists():
                base_clip = (
                    ImageClip(str(spec.bg_image_path))
                    .resize(height=self.resolution[1])
                    .set_duration(duration)
                )
            else:
                color = spec.bg_color or "#020617"  # deep slate fallback
                rgb = _hex_to_rgb(color)
                base_clip = ColorClip(size=self.resolution, color=rgb).set_duration(duration)

            # Simple title overlay near the top of the frame
            txt_clip = (
                base_clip
                .fx(CompositeVideoClip, [])
            )  # placeholder; title rendering can be extended later

            final_clip = base_clip.set_audio(audio_clip)
            clips.append(final_clip)

        if not clips:
            raise ValueError("No slides were provided to build the video.")

        video = concatenate_videoclips(clips, method="compose")
        video.write_videofile(
            str(self.output_path),
            codec="libx264",
            audio_codec="aac",
            fps=24,
        )
        video.close()

        return self.output_path

