"""
Mahabharata Human-Review Importer (Phase 2A).
Enforces:
- Export manifest validation (rejects missing, extra, duplicate, altered, or stale rows)
- Mandatory reviewer, ISO-8601 reviewed_at, and source_evidence on approved/rejected decisions
- Idempotent re-imports via decision_fingerprint
- Append-only historical preservation in alignment_reviews (explicit --allow-supersede for changes)
- Strict separation of semantic alignment approval vs. licensing clearance
"""

import csv
import hashlib
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = BACKEND_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)
sys.path.append(str(BACKEND_DIR))

from corpus_schema import DEFAULT_DB_PATH, ensure_phase2a_schema
from scripts.export_mbh_review import compute_candidate_checksum

VALID_STATES = {"unverified_aligned", "approved", "rejected"}


class ReviewIntegrityError(Exception):
    """Raised when review CSV/manifest validation or state invariants fail."""


def _compute_decision_fingerprint(row: dict) -> str:
    fields = [
        row["verse_id"],
        row["candidate_checksum"],
        row["review_status"],
        str(row.get("source_verified", "0")).strip(),
        (row.get("translation_manifest_id") or "").strip(),
        (row.get("reviewer") or "").strip(),
        (row.get("reviewed_at") or "").strip(),
        (row.get("source_evidence") or "").strip(),
        (row.get("notes") or "").strip(),
    ]
    return hashlib.sha256("\x1f".join(fields).encode("utf-8")).hexdigest()


def apply_mbh_review(
    csv_path: Path,
    manifest_path: Path,
    db_path: Path = DEFAULT_DB_PATH,
    audit_jsonl_path: Path = LOGS_DIR / "mbh_review_audit.jsonl",
    allow_supersede: bool = False,
) -> dict:
    if not csv_path.exists():
        raise ReviewIntegrityError(f"Review CSV not found: {csv_path}")
    if not manifest_path.exists():
        raise ReviewIntegrityError(f"Export manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    export_id = manifest["export_id"]
    expected_ids = set(manifest["ordered_verse_ids"])
    expected_checksums = manifest["per_row_checksums"]

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        csv_rows = list(csv.DictReader(f))

    if len(csv_rows) != manifest["expected_row_count"]:
        raise ReviewIntegrityError(
            f"Row count mismatch: expected {manifest['expected_row_count']}, got {len(csv_rows)}"
        )

    seen_ids: set[str] = set()
    for row in csv_rows:
        vid = (row.get("verse_id") or "").strip()
        if not vid:
            raise ReviewIntegrityError("Missing verse_id in CSV")
        if vid in seen_ids:
            raise ReviewIntegrityError(f"Duplicate verse_id in CSV: {vid}")
        if vid not in expected_ids:
            raise ReviewIntegrityError(f"Unexpected verse_id not in export manifest: {vid}")
        seen_ids.add(vid)

        if (row.get("export_id") or "").strip() != export_id:
            raise ReviewIntegrityError(f"Stale or mismatched export_id at {vid}")

        actual_chk = compute_candidate_checksum(
            vid,
            row.get("sanskrit") or "",
            row.get("candidate_translation") or "",
            row.get("source_id") or "",
        )
        if actual_chk != (row.get("candidate_checksum") or "").strip() or actual_chk != expected_checksums[vid]:
            raise ReviewIntegrityError(f"Altered candidate row / checksum mismatch at {vid}")

        status = (row.get("review_status") or "").strip()
        if status not in VALID_STATES:
            raise ReviewIntegrityError(f"Invalid review_status '{status}' at {vid}")

        if status in ("approved", "rejected"):
            reviewer = (row.get("reviewer") or "").strip()
            reviewed_at = (row.get("reviewed_at") or "").strip()
            evidence = (row.get("source_evidence") or "").strip()
            if not reviewer or not reviewed_at or not evidence:
                raise ReviewIntegrityError(
                    f"Missing mandatory reviewer/reviewed_at/source_evidence for {status} decision at {vid}"
                )
            try:
                datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ReviewIntegrityError(f"Invalid ISO-8601 reviewed_at '{reviewed_at}' at {vid}") from exc

    missing = expected_ids - seen_ids
    if missing:
        raise ReviewIntegrityError(f"Missing expected verse_ids from CSV: {sorted(missing)[:5]}")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase2a_schema(conn)

    # Verify export batch exists in DB
    batch_row = conn.execute(
        "SELECT export_batch_sha256 FROM mbh_export_batches WHERE export_id = ?", (export_id,)
    ).fetchone()
    if not batch_row or batch_row["export_batch_sha256"] != manifest["export_batch_sha256"]:
        conn.close()
        raise ReviewIntegrityError(f"Export batch '{export_id}' not registered or checksum mismatch in DB")

    stats = {
        "pending_unverified": 0,
        "idempotent_skipped": 0,
        "approved_promoted": 0,
        "approved_held_licensing": 0,
        "rejected_reverted": 0,
    }
    audit_entries: list[str] = []

    with conn:
        for row in csv_rows:
            vid = row["verse_id"].strip()
            status = row["review_status"].strip()

            db_verse = conn.execute(
                "SELECT sanskrit, translation_status, source_status FROM verses WHERE id = ? AND scripture = 'MAHABHARATA'",
                (vid,),
            ).fetchone()
            if not db_verse or db_verse["sanskrit"] != row["sanskrit"]:
                raise ReviewIntegrityError(f"Stale DB state: sanskrit changed or missing for {vid}")

            latest = conn.execute(
                "SELECT review_id, decision_fingerprint, review_status, reviewed_at FROM alignment_reviews WHERE verse_id = ? ORDER BY review_id DESC LIMIT 1",
                (vid,),
            ).fetchone()

            if status == "unverified_aligned":
                if latest and latest["review_status"] in ("approved", "rejected"):
                    raise ReviewIntegrityError(
                        f"Cannot regress previously {latest['review_status']} verse {vid} back to unverified_aligned"
                    )
                stats["pending_unverified"] += 1
                continue

            fp = _compute_decision_fingerprint(row)
            if latest and latest["decision_fingerprint"] == fp:
                stats["idempotent_skipped"] += 1
                continue

            supersedes_id = None
            if latest:
                if not allow_supersede:
                    raise ReviewIntegrityError(
                        f"Historical decision exists for {vid} ({latest['review_status']}); pass allow_supersede=True with newer timestamp and notes"
                    )
                if not (row.get("notes") or "").strip():
                    raise ReviewIntegrityError(f"Superseding decision at {vid} requires non-empty notes")
                if row["reviewed_at"].strip() <= latest["reviewed_at"]:
                    raise ReviewIntegrityError(f"Superseding reviewed_at at {vid} must be strictly newer")
                supersedes_id = latest["review_id"]

            src_ver = 1 if str(row.get("source_verified", "0")).strip() in ("1", "true", "True") else 0
            manifest_id = (row.get("translation_manifest_id") or "").strip() or None
            promoted = 0

            if status == "rejected":
                conn.execute(
                    """
                    UPDATE verses
                    SET translation = '',
                        translator = '',
                        source_id = 'mbh_json_v1',
                        translation_status = 'missing',
                        data_status = 'sanskrit_only',
                        translation_manifest_id = NULL
                    WHERE id = ? AND scripture = 'MAHABHARATA'
                    """,
                    (vid,),
                )
                stats["rejected_reverted"] += 1
            elif status == "approved":
                # Check independent licensing clearance before promoting translation_status
                cleared_manifest = None
                if manifest_id:
                    cleared_manifest = conn.execute(
                        "SELECT verification_status, redistribution_cleared FROM corpus_provenance_manifests WHERE manifest_id = ?",
                        (manifest_id,),
                    ).fetchone()

                if (
                    cleared_manifest
                    and cleared_manifest["verification_status"] == "verified"
                    and cleared_manifest["redistribution_cleared"] == 1
                ):
                    promoted = 1
                    new_src_status = "edition_verified" if src_ver else db_verse["source_status"]
                    new_data_status = "verified" if new_src_status == "edition_verified" else "unverified"
                    conn.execute(
                        """
                        UPDATE verses
                        SET source_status = ?,
                            translation_status = 'verified_prose',
                            data_status = ?,
                            translation_manifest_id = ?
                        WHERE id = ? AND scripture = 'MAHABHARATA'
                        """,
                        (new_src_status, new_data_status, manifest_id, vid),
                    )
                    stats["approved_promoted"] += 1
                else:
                    # Alignment approved, but licensing not cleared -> hold at unverified_aligned
                    stats["approved_held_licensing"] += 1

            conn.execute(
                """
                INSERT INTO alignment_reviews (
                    verse_id, export_id, candidate_checksum, decision_fingerprint,
                    previous_translation_status, review_status, source_verified,
                    translation_manifest_id, promoted_to_verified_prose,
                    supersedes_review_id, reviewer, reviewed_at, source_evidence, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vid,
                    export_id,
                    row["candidate_checksum"].strip(),
                    fp,
                    db_verse["translation_status"],
                    status,
                    src_ver,
                    manifest_id,
                    promoted,
                    supersedes_id,
                    row["reviewer"].strip(),
                    row["reviewed_at"].strip(),
                    row["source_evidence"].strip(),
                    (row.get("notes") or "").strip(),
                ),
            )
            audit_entries.append(
                json.dumps(
                    {
                        "verse_id": vid,
                        "export_id": export_id,
                        "review_status": status,
                        "promoted_to_verified_prose": promoted,
                        "translation_manifest_id": manifest_id,
                        "reviewer": row["reviewer"].strip(),
                        "reviewed_at": row["reviewed_at"].strip(),
                        "supersedes_review_id": supersedes_id,
                    },
                    ensure_ascii=False,
                )
            )

    if audit_entries:
        with open(audit_jsonl_path, "a", encoding="utf-8") as af:
            af.write("\n".join(audit_entries) + "\n")

    conn.execute("INSERT INTO verses_fts(verses_fts) VALUES('integrity-check')")
    conn.close()
    return stats

