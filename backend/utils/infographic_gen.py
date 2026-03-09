from __future__ import annotations

from typing import Optional


def build_infographic_prompt(
    *,
    topic: str,
    audience: str,
    content_type: str,
    content: str,
    company_name: Optional[str] = None,
    company_description: Optional[str] = None,
) -> str:
    """
    Build an image-generation prompt for a brand-aware marketing infographic.

    This focuses on visual style and composition, not on embedding text into
    the image, because platform overlays or captions will handle wording.
    """
    brand_lines = []
    if company_name:
        brand_lines.append(f"Brand: {company_name}.")
    if company_description:
        brand_lines.append(f"Brand essence: {company_description}.")

    base = [
        "Design a clean marketing illustration for a digital campaign.",
        f"Theme: {topic}.",
        f"Intended audience: {audience}.",
    ]

    if brand_lines:
        base.extend(brand_lines)

    if content_type == "linkedin":
        base.append(
            "Style: square aspect ratio, minimalist corporate look, soft gradients, "
            "no words or lettering inside the image, suitable as a LinkedIn post hero visual."
        )
    else:
        base.append(
            "Style: vertical 9:16 aspect ratio, dynamic but polished composition, "
            "clear focal point, no text or UI chrome, suitable as a Reels or Shorts background."
        )

    base.append("Avoid logos and realistic faces; focus on abstract shapes or scenes.")

    base.append(
        "Take inspiration from the following content summary but do not render text from it directly:"
    )
    base.append(content[:800])

    return " ".join(base)

