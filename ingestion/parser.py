from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import yaml


REQUIRED_FIELDS = {"doc_id", "title", "category", "tech_stack", "timeframe"}
VALID_CATEGORIES = {"architecture", "experience", "behavioral", "playbooks", "faq"}


@dataclass(frozen=True)
class ChildChunk:
    child_id: str
    parent_id: str
    doc_id: str
    title: str
    category: str
    text: str


@dataclass(frozen=True)
class ParentSection:
    parent_id: str
    doc_id: str
    title: str
    section_heading: str
    category: str
    tech_stack: list[str]
    timeframe: str
    text: str
    children: list[ChildChunk]


@dataclass(frozen=True)
class ParsedDocument:
    file_path: str
    content_hash: str
    doc_id: str
    title: str
    category: str
    tech_stack: list[str]
    timeframe: str
    parents: list[ParentSection]


def compute_sha256(raw_text: str) -> str:
    return hashlib.sha256(raw_text.encode("utf-8")).hexdigest()


def split_frontmatter(raw_text: str, file_path: Path) -> tuple[dict, str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"{file_path}: Missing valid YAML frontmatter block.")
    meta = yaml.safe_load(match.group(1)) or {}
    missing = REQUIRED_FIELDS - set(meta.keys())
    if missing:
        raise ValueError(f"{file_path}: Missing frontmatter fields: {sorted(missing)}")
    if meta["category"] not in VALID_CATEGORIES:
        raise ValueError(f"{file_path}: Invalid category '{meta['category']}'.")
    return meta, match.group(2).strip()


def slice_child_chunks(text: str, max_chars: int = 250, overlap: int = 40) -> list[str]:
    """Splits a parent section into ~250-char overlapping slices respecting sentence boundaries."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= max_chars:
        return [cleaned] if cleaned else []

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    chunks: list[str] = []
    current = ""

    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            step = max_chars - overlap
            for start in range(0, len(sentence), step):
                chunks.append(sentence[start : start + max_chars].strip())
            continue

        candidate = f"{current} {sentence}".strip() if current else sentence
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current.strip())
            tail = current[-overlap:].strip() if overlap > 0 else ""
            current = f"{tail} {sentence}".strip()

    if current.strip():
        chunks.append(current.strip())
    return chunks


def parse_markdown_file(file_path: Path) -> ParsedDocument:
    raw_text = file_path.read_text(encoding="utf-8")
    content_hash = compute_sha256(raw_text)
    meta, body = split_frontmatter(raw_text, file_path)

    doc_id = str(meta["doc_id"]).strip()
    title = str(meta["title"]).strip()
    category = str(meta["category"]).strip()
    tech_stack = [str(item) for item in meta.get("tech_stack", [])]
    timeframe = str(meta["timeframe"]).strip()

    # Split body by Level-2 headings (## ) into Parent sections
    raw_sections = re.split(r"(?m)^##\s+", body)
    parents: list[ParentSection] = []

    for sec_idx, raw_sec in enumerate(raw_sections):
        sec_clean = raw_sec.strip()
        if not sec_clean:
            continue
        lines = sec_clean.splitlines()
        heading = lines[0].strip()
        sec_body = "\n".join(lines[1:]).strip() or heading
        tech_label = ", ".join(tech_stack)
        full_parent_text = (
            f"{title} — {heading} [Timeframe: {timeframe} | Stack: {tech_label}]\n{sec_body}"
        )[:2500]
        parent_id = f"parent:{doc_id}:{sec_idx}"

        child_texts = slice_child_chunks(full_parent_text, max_chars=250, overlap=40)
        children = [
            ChildChunk(
                child_id=f"{doc_id}__sec{sec_idx}__c{c_idx}",
                parent_id=parent_id,
                doc_id=doc_id,
                title=f"{title} ({heading})",
                category=category,
                text=c_text,
            )
            for c_idx, c_text in enumerate(child_texts)
        ]

        parents.append(
            ParentSection(
                parent_id=parent_id,
                doc_id=doc_id,
                title=title,
                section_heading=heading,
                category=category,
                tech_stack=tech_stack,
                timeframe=timeframe,
                text=full_parent_text,
                children=children,
            )
        )

    return ParsedDocument(
        file_path=str(file_path),
        content_hash=content_hash,
        doc_id=doc_id,
        title=title,
        category=category,
        tech_stack=tech_stack,
        timeframe=timeframe,
        parents=parents,
    )