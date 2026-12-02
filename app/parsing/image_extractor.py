"""Vision captioner — the multimodal bridge. Ported from notebook §⑤.

OpenAI has no image-embedding endpoint, so each image is described by a vision model (structured
ImageCaption + OCR) and that text is embedded. Offline/no-key -> heading-derived stand-in.
"""
from __future__ import annotations

import base64

from app.core.config import get_settings
from app.core.models import ImageCaption, strict_schema

_SYSTEM = (
    "Label this image from a K-2 lesson so teachers can retrieve it by query. Return image_type, "
    "content, educational_purpose, and ocr_text (exact in-image text)."
)


def _b64(path: str) -> str:
    with open(path, "rb") as fh:
        return base64.b64encode(fh.read()).decode()


def caption_image(image_path: str, context: str) -> ImageCaption:
    cfg = get_settings()
    if not cfg.openai_live:
        return ImageCaption(
            image_type="diagram",
            content=f"Illustration near: {context[:80]}",
            educational_purpose="Shows the parts children build and name.",
            ocr_text="",
        )
    from openai import OpenAI

    client = OpenAI(api_key=cfg.openai_api_key)
    resp = client.chat.completions.create(
        model=cfg.vision_model,
        temperature=0,
        messages=[
            {"role": "system", "content": _SYSTEM},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"Lesson context: {context}"},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{_b64(image_path)}"}},
                ],
            },
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "ImageCaption", "strict": True, "schema": strict_schema(ImageCaption)},
        },
    )
    return ImageCaption.model_validate_json(resp.choices[0].message.content)
