import json
from pathlib import Path
from dotenv import load_dotenv

from ingestion.parser import ParsedDocument, parse_markdown_file
from ingestion.storage import IngestionStorage


def run_ingestion(kb_dir: Path = Path("kb")) -> None:
    load_dotenv()
    storage = IngestionStorage()
    storage.ensure_collection()

    manifest_path = storage.data_dir / "ingest_manifest.json"
    manifest: dict[str, dict] = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {}
    )

    md_files = sorted(kb_dir.rglob("*.md"))
    if not md_files:
        raise FileNotFoundError(f"No Markdown files found under {kb_dir.resolve()}")

    parsed_docs: list[ParsedDocument] = [parse_markdown_file(f) for f in md_files]
    active_doc_ids = {doc.doc_id for doc in parsed_docs}
    changed_doc_ids: set[str] = set()
    upserted_vectors = 0

    for doc in parsed_docs:
        prev = manifest.get(doc.doc_id)
        if prev and prev["content_hash"] == doc.content_hash:
            print(f"[SKIP] Unchanged: {doc.doc_id}")
            continue

        count = storage.upsert_document(doc)
        upserted_vectors += count
        changed_doc_ids.add(doc.doc_id)

        manifest[doc.doc_id] = {
            "file_path": doc.file_path,
            "content_hash": doc.content_hash,
        }
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"[UPSERT] {doc.doc_id} -> {len(doc.parents)} parents, {count} child vectors")

    removed_doc_ids = set(manifest.keys()) - active_doc_ids
    for removed_id in removed_doc_ids:
        storage.delete_doc_vectors(removed_id)
        del manifest[removed_id]
        changed_doc_ids.add(removed_id)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"[DELETE] Removed orphaned doc_id: {removed_id}")

    storage.sync_kv_and_snapshots(parsed_docs, changed_doc_ids)

    total_children = sum(len(p.children) for d in parsed_docs for p in d.parents)
    print(
        f"\nIngestion complete: {len(parsed_docs)} docs | {total_children} total child chunks | "
        f"{upserted_vectors} vectors updated."
    )


if __name__ == "__main__":
    run_ingestion()