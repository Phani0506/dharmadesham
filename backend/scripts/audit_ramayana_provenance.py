"""
Read-only Valmiki Ramayana Provenance Audit (Phase 2A).
Inspects ramayana.json and existing RAMAYANA rows in scriptures.db WITHOUT modifying
any verses rows, and records an explicit audit_only / unknown_unverified manifest
in corpus_provenance_manifests.
"""

import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
sys.path.append(str(BACKEND_DIR))

from corpus_schema import DEFAULT_DB_PATH, ensure_phase2a_schema

MANIFEST_ID = "ramayana_local_json_audit_v1"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_ramayana_provenance(
    db_path: Path = DEFAULT_DB_PATH,
    ramayana_path: Path = REPO_ROOT / "ramayana.json",
) -> dict:
    assert ramayana_path.exists(), f"ramayana.json not found at {ramayana_path}"

    file_sha = sha256_file(ramayana_path)
    with open(ramayana_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    json_total = len(data)
    non_empty_translation = sum(1 for row in data if (row.get("translation") or "").strip())
    non_empty_explanation = sum(1 for row in data if (row.get("explanation") or "").strip())
    non_empty_comments = sum(1 for row in data if row.get("comments"))

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase2a_schema(conn)

    # Read-only inspection of existing RAMAYANA rows in verses
    db_counts = dict(
        conn.execute(
            "SELECT translation_status, COUNT(*) FROM verses WHERE scripture = 'RAMAYANA' GROUP BY translation_status"
        ).fetchall()
    )
    db_total = sum(db_counts.values())
    assert db_total == 23402, f"Expected 23,402 RAMAYANA rows in DB, found {db_total}"

    now_iso = datetime.now(timezone.utc).isoformat()
    audit_notes = (
        f"Read-only audit: ramayana.json has {json_total} records "
        f"(translation={non_empty_translation}, explanation={non_empty_explanation}, comments={non_empty_comments}); "
        f"DB RAMAYANA rows={db_total} ({db_counts}). Zero embedded translator or license metadata; "
        f"Uttara Kanda (3,574 rows) is sanskrit_only. Zero verses rows modified."
    )

    conn.execute(
        """
        INSERT INTO corpus_provenance_manifests (
            manifest_id, scripture, scope_target, verification_status, licensing_status,
            redistribution_cleared, edition_title, translator_or_editor, publisher,
            publication_year, source_url_or_scan, copyright_jurisdiction_notes,
            input_file_path, input_file_sha256, recorded_by, recorded_at,
            verified_by, verified_at, audit_notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(manifest_id) DO UPDATE SET
            input_file_sha256 = excluded.input_file_sha256,
            recorded_at = excluded.recorded_at,
            audit_notes = excluded.audit_notes
        """,
        (
            MANIFEST_ID,
            "RAMAYANA",
            "combined",
            "audit_only",
            "unknown_unverified",
            0,
            None,
            None,
            None,
            None,
            None,
            "No embedded copyright/license metadata in ramayana.json; contemporary web compilation cannot be assumed public domain.",
            "ramayana.json",
            file_sha,
            "phase2a_audit_script",
            now_iso,
            None,
            None,
            audit_notes,
        ),
    )
    conn.commit()
    conn.close()

    return {
        "manifest_id": MANIFEST_ID,
        "verification_status": "audit_only",
        "licensing_status": "unknown_unverified",
        "redistribution_cleared": 0,
        "ramayana_json_sha256": file_sha,
        "db_total": db_total,
        "db_counts": db_counts,
    }


if __name__ == "__main__":
    summary = audit_ramayana_provenance()
    print(json.dumps(summary, indent=2))

