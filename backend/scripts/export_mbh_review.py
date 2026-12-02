"""
Mahabharata 93-Row Human-Review Exporter (Phase 2A).
Reads the 93 MAHABHARATA unverified_aligned rows from scriptures.db (read-only)
and exports a checksummed CSV + manifest JSON ready for human review.
"""

import csv
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REVIEWS_DIR = BACKEND_DIR / "data" / "reviews"
sys.path.append(str(BACKEND_DIR))

from corpus_schema import DEFAULT_DB_PATH, ensure_phase2a_schema

CSV_HEADERS = [
    "export_id",
    "verse_id",
    "book_or_kanda",
    "chapter_or_sarga",
    "verse_num",
    "source_reference",
    "source_id",
    "sanskrit",
    "transliteration",
    "candidate_translation",
    "candidate_checksum",
    "review_status",
    "source_verified",
    "translation_manifest_id",
    "reviewer",
    "reviewed_at",
    "source_evidence",
    "notes",
]


def compute_candidate_checksum(
    verse_id: str, sanskrit: str, candidate_translation: str, source_id: str
) -> str:
    payload = f"{verse_id}\x1f{sanskrit}\x1f{candidate_translation}\x1f{source_id}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def export_mbh_review(
    db_path: Path = DEFAULT_DB_PATH,
    out_csv: Path = REVIEWS_DIR / "mbh_review_93.csv",
    out_manifest: Path = REVIEWS_DIR / "mbh_review_93.manifest.json",
) -> dict:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase2a_schema(conn)

    rows = conn.execute(
        """
        SELECT id, book_or_kanda, chapter_or_sarga, verse_num, source_reference,
               source_id, sanskrit, transliteration, translation
        FROM verses
        WHERE scripture = 'MAHABHARATA' AND translation_status = 'unverified_aligned'
        ORDER BY sequence_order ASC
        """
    ).fetchall()

    now_dt = datetime.now(timezone.utc)
    export_id = f"mbh_review_{now_dt.strftime('%Y%m%dT%H%M%SZ')}"
    exported_at = now_dt.isoformat()

    ordered_ids: list[str] = []
    per_row_checksums: dict[str, str] = {}

    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writeheader()
        for r in rows:
            vid = r["id"]
            chk = compute_candidate_checksum(
                vid, r["sanskrit"], r["translation"], r["source_id"]
            )
            ordered_ids.append(vid)
            per_row_checksums[vid] = chk
            writer.writerow(
                {
                    "export_id": export_id,
                    "verse_id": vid,
                    "book_or_kanda": r["book_or_kanda"],
                    "chapter_or_sarga": r["chapter_or_sarga"],
                    "verse_num": r["verse_num"],
                    "source_reference": r["source_reference"],
                    "source_id": r["source_id"],
                    "sanskrit": r["sanskrit"],
                    "transliteration": r["transliteration"] or "",
                    "candidate_translation": r["translation"],
                    "candidate_checksum": chk,
                    "review_status": "unverified_aligned",
                    "source_verified": "0",
                    "translation_manifest_id": "",
                    "reviewer": "",
                    "reviewed_at": "",
                    "source_evidence": "",
                    "notes": "",
                }
            )

    batch_hash = hashlib.sha256(
        json.dumps(
            {"export_id": export_id, "ordered_verse_ids": ordered_ids, "per_row_checksums": per_row_checksums},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    manifest = {
        "export_id": export_id,
        "exported_at": exported_at,
        "expected_row_count": len(rows),
        "ordered_verse_ids": ordered_ids,
        "per_row_checksums": per_row_checksums,
        "export_batch_sha256": batch_hash,
    }
    out_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    with conn:
        conn.execute(
            """
            INSERT INTO mbh_export_batches (export_id, exported_at, row_count, export_batch_sha256, manifest_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (export_id, exported_at, len(rows), batch_hash, json.dumps(manifest)),
        )
    conn.close()
    return manifest


if __name__ == "__main__":
    m = export_mbh_review()
    print(f"Exported {m['expected_row_count']} rows (export_id={m['export_id']})")

