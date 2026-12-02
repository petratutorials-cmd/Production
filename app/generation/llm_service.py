"""LLM structured-output calls (OpenAI). Ported from notebook §⑨/⑨b.

Thin, swappable boundary: the generator asks for a validated Pydantic object; the provider is hidden
here (spec §9 — change LLM providers without rewriting the app).
"""
from __future__ import annotations

from app.core.config import Settings
from app.core.models import AuthoredLesson, InstrumentSpec, strict_schema
from app.generation.prompt_templates import AUTHOR_SYSTEM, INSTRUMENT_SYSTEM, author_user


def _client(settings: Settings):
    from openai import OpenAI

    return OpenAI(api_key=settings.openai_api_key)


def author_lesson(story: str, pairs, evidence_ctx: str, settings: Settings) -> AuthoredLesson:
    resp = _client(settings).chat.completions.create(
        model=settings.gen_model,
        temperature=0.4,
        messages=[
            {"role": "system", "content": AUTHOR_SYSTEM},
            {"role": "user", "content": author_user(story, pairs, evidence_ctx)},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "AuthoredLesson", "strict": True, "schema": strict_schema(AuthoredLesson)},
        },
    )
    return AuthoredLesson.model_validate_json(resp.choices[0].message.content)


def propose_instrument(story: str, settings: Settings) -> InstrumentSpec:
    resp = _client(settings).chat.completions.create(
        model=settings.gen_model,
        temperature=0.3,
        messages=[
            {"role": "system", "content": INSTRUMENT_SYSTEM},
            {"role": "user", "content": story},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "InstrumentSpec", "strict": True, "schema": strict_schema(InstrumentSpec)},
        },
    )
    return InstrumentSpec.model_validate_json(resp.choices[0].message.content)
