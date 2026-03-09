from __future__ import annotations

import os
from io import BytesIO
from pathlib import Path
from typing import Optional

from google import genai
from PIL import Image, ImageDraw, ImageFont


class ImageAgent:
    """
    Abstraction for AI-based image generation.

    This implementation uses Google's Gemini image API via the `google-genai`
    SDK when an API key is available, and falls back to a local placeholder
    PNG when it is not.
    """

    def __init__(self, base_tmp_dir: Path) -> None:
        self.base_tmp_dir = base_tmp_dir
        # Support a couple of common env var names for the Gemini key.
        self.api_key: Optional[str] = (
            os.getenv("IMAGE_API_KEY")
            or os.getenv("GEMINI_API_KEY")
            or os.getenv("GOOGLE_API_KEY")
        )
        # Default to a modern Gemini image model; override via env if needed.
        self.model_name = os.getenv("IMAGE_MODEL_NAME", "gemini-2.5-flash-image")

        self._client: Optional[genai.Client] = None
        if self.api_key:
            # The client can also pick the key up from GEMINI_API_KEY, but we pass
            # it explicitly to keep things obvious.
            self._client = genai.Client(api_key=self.api_key)

    async def generate_image(self, prompt: str) -> Path:
        """
        Generate a single PNG image for the given `prompt`.

        When a Gemini API key is configured, this calls the image model and
        saves the returned bytes. Otherwise, it generates a simple placeholder
        graphic using Pillow so that the UI continues to function.
        """
        safe_stem = "img_" + str(abs(hash(prompt)))
        out_path = self.base_tmp_dir / f"{safe_stem}.png"

        # If no configured client, fall back to a local placeholder.
        if not self._client:
            return self._render_placeholder(prompt, out_path)

        try:
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    # Request only image data; text summary is optional.
                    response_modalities=[genai.types.Modality.IMAGE],
                ),
            )

            # The response can contain multiple parts; we take the first image.
            image_bytes: Optional[bytes] = None
            for candidate in response.candidates or []:
                for part in candidate.content.parts:
                    inline_data = getattr(part, "inline_data", None)
                    if inline_data and getattr(inline_data, "data", None):
                        image_bytes = inline_data.data
                        break
                if image_bytes:
                    break

            if not image_bytes:
                # If the API did not return an image for some reason, fall back.
                return self._render_placeholder("Image API returned no data", out_path)

            img = Image.open(BytesIO(image_bytes))
            img.save(out_path, format="PNG")
            return out_path

        except Exception:
            # On any failure, generate a local placeholder so callers still
            # receive a usable file path.
            return self._render_placeholder("Image API error", out_path)

    def _render_placeholder(self, label: str, out_path: Path) -> Path:
        """Render a simple branded placeholder PNG for local development."""
        size = (1024, 1024)
        background_color = (15, 23, 42)
        accent_color = (56, 189, 248)

        image = Image.new("RGB", size, background_color)
        draw = ImageDraw.Draw(image)

        text = "Placeholder\nInfographic"
        try:
            font = ImageFont.load_default()
        except Exception:  # noqa: BLE001
            font = None

        text_w, text_h = draw.multiline_textsize(text, font=font)
        x = (size[0] - text_w) / 2
        y = (size[1] - text_h) / 2
        draw.rounded_rectangle(
            (x - 24, y - 24, x + text_w + 24, y + text_h + 24),
            radius=24,
            fill=(30, 64, 175),
        )
        draw.multiline_text(
            (x, y),
            text,
            fill=accent_color,
            font=font,
            align="center",
        )

        image.save(out_path, format="PNG")
        return out_path


