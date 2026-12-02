"""SQLAlchemy ORM — normalized metadata + vectors (pgvector). Spec §8.

Large binaries (PDFs, rasters) live in GCS; the DB holds references + metadata + embeddings only.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

try:  # pgvector is required in prod; keep import soft so ORM imports offline
    from pgvector.sqlalchemy import Vector
except Exception:  # noqa: BLE001
    Vector = lambda dim: Text  # type: ignore

EMBED_DIM = 3072


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"
    document_id: Mapped[str] = mapped_column(String, primary_key=True)
    bundle_id: Mapped[str] = mapped_column(String, index=True)
    doc_id: Mapped[str] = mapped_column(String, index=True)
    doc_kind: Mapped[str] = mapped_column(String)
    audience: Mapped[str] = mapped_column(String)
    source_uri: Mapped[str] = mapped_column(String)
    source_filename: Mapped[str] = mapped_column(String)
    file_checksum: Mapped[str] = mapped_column(String, index=True)
    file_size: Mapped[int] = mapped_column(BigInteger, default=0)
    mime_type: Mapped[str] = mapped_column(String, default="application/pdf")
    document_version: Mapped[int] = mapped_column(Integer, default=1)
    processing_status: Mapped[str] = mapped_column(String, default="pending", index=True)
    parser_version: Mapped[str] = mapped_column(String, default="")
    pipeline_version: Mapped[str] = mapped_column(String, default="")
    ingestion_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    chunks: Mapped[list[ChunkRow]] = relationship(back_populates="document", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("file_checksum", "bundle_id", "doc_kind", name="uq_doc_identity"),)


class ParsedArtifact(Base):
    __tablename__ = "parsed_artifacts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    document_version: Mapped[int] = mapped_column(Integer, default=1)
    gcs_uri: Mapped[str] = mapped_column(String)
    schema_version: Mapped[str] = mapped_column(String)
    parser: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class ImageRow(Base):
    __tablename__ = "images"
    image_id: Mapped[str] = mapped_column(String, primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    gcs_uri: Mapped[str] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String)
    caption: Mapped[str] = mapped_column(Text, default="")
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[dict] = mapped_column(JSONB, default=dict)


class ChunkRow(Base):
    __tablename__ = "chunks"
    chunk_id: Mapped[str] = mapped_column(String, primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    bundle_id: Mapped[str] = mapped_column(String, index=True)
    doc_id: Mapped[str] = mapped_column(String, index=True)
    doc_kind: Mapped[str] = mapped_column(String, index=True)
    audience: Mapped[str] = mapped_column(String, index=True)
    modality: Mapped[str] = mapped_column(String, index=True)
    stage: Mapped[str] = mapped_column(String, index=True)
    page_no: Mapped[int] = mapped_column(Integer)
    page_id: Mapped[str] = mapped_column(String, index=True)
    parent_chunk_id: Mapped[str | None] = mapped_column(String, nullable=True)
    content: Mapped[str] = mapped_column(Text)
    n_tokens: Mapped[int] = mapped_column(Integer, default=0)
    content_sha: Mapped[str] = mapped_column(String, index=True)
    embedding_model: Mapped[str] = mapped_column(String, default="")
    embedding_version: Mapped[str] = mapped_column(String, default="")
    image_uri: Mapped[str | None] = mapped_column(String, nullable=True)
    embedding = mapped_column(Vector(EMBED_DIM), nullable=True)
    document: Mapped[Document] = relationship(back_populates="chunks")


class CrossLinkRow(Base):
    __tablename__ = "cross_links"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bundle_id: Mapped[str] = mapped_column(String, index=True)
    stage: Mapped[str] = mapped_column(String)
    teacher_chunk_id: Mapped[str] = mapped_column(String)
    activity_chunk_id: Mapped[str] = mapped_column(String)


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(String, index=True)
    kind: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
