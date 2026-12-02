"""Shared, versioned data contracts (Pydantic), ported verbatim from notebook §②.

These are the nouns of the system. Typed in/out means malformed data fails at the boundary.
Any change here is a schema change — bump JSON_SCHEMA_VERSION and add a migration/compat note.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

JSON_SCHEMA_VERSION = "1.0.0"

DocKind = Literal["teacher_plan", "activity_guide", "family_sheet", "document"]
Audience = Literal["teacher", "student", "family"]
Modality = Literal["text", "table", "picture", "page_image"]
ProcessingStatus = Literal["pending", "parsing", "chunking", "embedding", "indexed", "failed"]


# ---------------- ingestion / lineage ----------------
class DocRef(BaseModel):
    document_id: str
    bundle_id: str
    doc_id: str
    doc_kind: DocKind
    audience: Audience
    lesson_folder: str
    grade_band: str
    program: str
    source_uri: str
    source_filename: str
    file_checksum: str
    file_size: int = 0
    mime_type: str = "application/pdf"
    document_version: int = 1
    parser_version: str = ""
    pipeline_version: str = ""
    ingestion_timestamp: str = ""


# ---------------- parsing ----------------
class Section(BaseModel):
    header: str
    page_no: int
    text: str


class Visual(BaseModel):
    kind: Literal["picture", "page"]
    page_no: int
    image_path: str
    parser: str
    region: str = "body"  # body | page (header/footer/decoration figures are dropped at parse time)
    section_header: str | None = None  # the step/section this figure reads under (reading-order bound)
    bbox: list[float] | None = None


class ImageCaption(BaseModel):
    image_type: str
    content: str
    educational_purpose: str
    ocr_text: str


class ParsedDoc(BaseModel):
    schema_version: str = JSON_SCHEMA_VERSION
    parser: str
    body_pt: float = 0.0
    sections: list[Section]
    visuals: list[Visual]


# ---------------- chunking ----------------
class Chunk(BaseModel):
    chunk_id: str
    bundle_id: str
    doc_id: str
    document_id: str = ""
    doc_kind: DocKind
    audience: Audience
    modality: Modality
    stage: str
    header: str
    page_no: int
    page_id: str
    parent_chunk_id: str | None = None
    text: str
    n_tokens: int = 0
    source_path: str
    content_sha: str
    embedding_model: str = ""
    embedding_version: str = ""
    image_path: str | None = None


class CrossLink(BaseModel):
    relation: str
    stage: str
    teacher: str
    activity: str


class BundleManifest(BaseModel):
    schema_version: str = JSON_SCHEMA_VERSION
    bundle_id: str
    lesson_folder: str
    grade_band: str
    program: str
    lineage: dict
    documents: list[dict]
    chunks: list[Chunk]
    cross_links: list[CrossLink]


# ---------------- retrieval ----------------
class RetrievalQuery(BaseModel):
    text: str = Field(min_length=3)
    k: int = Field(5, ge=1, le=20)
    audience: Audience | None = None
    modality: Modality | None = None
    bundle_id: str | None = None
    stage: str | None = None


class RetrievedChunk(BaseModel):
    score: float
    via: str
    chunk_id: str
    doc_kind: DocKind
    stage: str
    modality: Modality
    source_file: str
    preview: str


class RetrievalResult(BaseModel):
    query: str
    mode: str
    results: list[RetrievedChunk]
    expanded: list[RetrievedChunk]


# ---------------- generation ----------------
class Authored(BaseModel):
    doc_kind: DocKind
    stage: str
    title: str
    body: str


class AuthoredLesson(BaseModel):
    lesson_title: str
    sections: list[Authored]


class GenSection(BaseModel):
    stage: str
    title: str
    body: str
    grounded_from: str | None = None
    image_ref: str | None = None
    image_path: str | None = None


class GenDoc(BaseModel):
    doc_kind: DocKind
    audience: Audience
    sections: list[GenSection]


class GeneratedLesson(BaseModel):
    lesson_title: str
    story_prompt: str
    documents: list[GenDoc]


class LessonRequest(BaseModel):
    story_prompt: str = Field(min_length=10)
    new_slug: str = Field(pattern=r"^[a-z0-9-]+$")


class PartSpec(BaseModel):
    name: str
    description: str


class InstrumentSpec(BaseModel):
    instrument_name: str
    parts: list[PartSpec]


def strict_schema(model: type[BaseModel]) -> dict:
    """OpenAI structured-outputs schema: additionalProperties:false + all-required, recursively."""
    schema = model.model_json_schema()

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                node["additionalProperties"] = False
                if "properties" in node:
                    node["required"] = list(node["properties"].keys())
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(schema)
    return schema
