"""Markdown heading-based policy chunker with deterministic IDs."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re


HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


@dataclass(frozen=True)
class PolicyChunk:
    """A single heading-scoped chunk from a Markdown policy document."""

    chunk_id: str
    text: str
    document: str
    section: str
    source_file: str
    chunk_index: int


def _make_chunk_id(source_file: str, section: str, chunk_index: int) -> str:
    raw = f"{source_file}::{section}::{chunk_index}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def chunk_markdown_file(path: Path) -> list[PolicyChunk]:
    """Split a Markdown policy file by headings, keeping document and section metadata."""
    content = path.read_text(encoding="utf-8")
    source_file = path.name
    doc_title = path.stem.replace("_", " ").title()

    chunks: list[PolicyChunk] = []
    current_h2 = "Overview"
    current_h3: str | None = None
    buffer: list[str] = []
    chunk_index = 0

    def flush() -> None:
        nonlocal chunk_index
        body = "\n".join(buffer).strip()
        buffer.clear()
        if not body:
            return
        section = f"{current_h2} > {current_h3}" if current_h3 else current_h2
        text = f"{doc_title} — {section}\n{body}"
        chunks.append(
            PolicyChunk(
                chunk_id=_make_chunk_id(source_file, section, chunk_index),
                text=text,
                document=doc_title,
                section=section,
                source_file=source_file,
                chunk_index=chunk_index,
            )
        )
        chunk_index += 1

    for line in content.splitlines():
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            heading_text = match.group(2).strip()
            if level == 1:
                flush()
                doc_title = heading_text
                current_h2 = "Overview"
                current_h3 = None
            elif level == 2:
                flush()
                current_h2 = heading_text
                current_h3 = None
            else:
                flush()
                current_h3 = heading_text
        else:
            buffer.append(line)

    flush()
    return chunks


def load_all_policy_chunks(policies_dir: Path) -> list[PolicyChunk]:
    """Load and chunk all Markdown policy files in sorted order."""
    all_chunks: list[PolicyChunk] = []
    for md_path in sorted(policies_dir.glob("*.md")):
        all_chunks.extend(chunk_markdown_file(md_path))
    return all_chunks
