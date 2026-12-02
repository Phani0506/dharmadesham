"""
Bhagavad Gita Verified Prose Ingestion Pipeline (Phase 2A).
Implements:
- Safeguard A: Manifest, Edition, Copyright & SHA-256 Verification Gate
- Safeguard B: Dual Structural (701/701 + Ch. 13 offset) & Content Validation Gate
- Non-Destructive UPDATE preserving sanskrit, transliteration, and word_meaning verbatim
- Independent translation verification vs. Sanskrit recension verification
"""

import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Optional

BACKEND_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = BACKEND_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)
sys.path.append(str(BACKEND_DIR))

from corpus_schema import DEFAULT_DB_PATH, ProvenanceManifest, ensure_phase2a_schema

HTML_ARTIFACT_RE = re.compile(r"<(?:p|br|div|span|i|b|strong|em)\b|&nbsp;|&amp;|&lt;|&gt;", re.IGNORECASE)
EMBEDDED_REF_RE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\b")

SENTINEL_ANCHORS = {
    "GITA_01_001": ("kurukshetra", "dhritarashtra", "dharma", "sons", "pandu"),
    "GITA_02_047": ("action", "work", "duty", "fruit", "fruits", "reward", "result"),
    "GITA_06_035": ("mind", "restless", "practice", "detachment", "renunciation", "dispassion"),
    "GITA_11_012": ("thousand", "suns", "splendour", "splendor", "effulgence", "radiance"),
    "GITA_13_001": ("prakriti", "nature", "purusha", "spirit", "field", "knower", "arjuna"),
    "GITA_13_002": ("body", "field", "kshetra", "knower"),
    "GITA_13_035": ("field", "knower", "supreme", "liberation", "prakriti", "nature", "goal"),
    "GITA_18_066": ("duties", "dharmas", "refuge", "surrender", "sins", "grieve"),
}


class GitaIngestionError(Exception):
    """Raised when Safeguard A or Safeguard B validation fails."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _gita_immutable_checksum(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        "SELECT id, sanskrit, transliteration, word_meaning FROM verses WHERE scripture = 'GITA' ORDER BY id"
    ).fetchall()
    h = hashlib.sha256()
    for r in rows:
        h.update(f"{r[0]}\x1f{r[1]}\x1f{r[2]}\x1f{r[3]}\n".encode("utf-8"))
    return h.hexdigest()


def validate_manifest(manifest_path: Path, prose_path: Path) -> ProvenanceManifest:
    """Safeguard A: Validate edition, copyright clearance, and SHA-256 integrity."""
    if not manifest_path.exists():
        raise GitaIngestionError(f"Manifest file missing: {manifest_path}")
    if not prose_path.exists():
        raise GitaIngestionError(f"Prose dataset missing: {prose_path}")

    with open(manifest_path, "r", encoding="utf-8") as f:
        raw_manifest = json.load(f)

    manifest = ProvenanceManifest(**raw_manifest)
    if manifest.scripture != "GITA":
        raise GitaIngestionError(f"Manifest scripture must be 'GITA', got '{manifest.scripture}'")
    if manifest.scope_target not in ("english_translation", "combined"):
        raise GitaIngestionError(f"Invalid scope_target for Gita prose: {manifest.scope_target}")
    if manifest.verification_status != "verified":
        raise GitaIngestionError(
            f"Manifest verification_status must be 'verified', got '{manifest.verification_status}'"
        )
    if not manifest.redistribution_cleared or manifest.licensing_status not in (
        "cleared_public_domain",
        "cleared_permissive_license",
    ):
        raise GitaIngestionError(
            f"Redistribution not cleared (licensing_status={manifest.licensing_status}, "
            f"redistribution_cleared={manifest.redistribution_cleared})"
        )
    for req_field in (
        manifest.edition_title,
        manifest.translator_or_editor,
        manifest.source_url_or_scan,
        manifest.copyright_jurisdiction_notes,
        manifest.verified_by,
        manifest.verified_at,
    ):
        if not req_field or not str(req_field).strip():
            raise GitaIngestionError("Manifest missing required edition/licensing/verifier attribution")

    actual_sha = sha256_file(prose_path)
    if actual_sha != manifest.input_file_sha256:
        raise GitaIngestionError(
            f"SHA-256 mismatch for {prose_path.name}: expected {manifest.input_file_sha256}, got {actual_sha}"
        )
    return manifest


def validate_gita_prose(
    conn: sqlite3.Connection,
    prose_path: Path,
    excluded_not_in_recension: Optional[list[str]] = None,
) -> tuple[list[dict], list[str], list[str]]:
    """
    Safeguard B: Dual Structural (701/701 or explicit 700/701 recension exclusion) + Content Validation Gate.
    Returns (validated_records, spotcheck_lines, excluded_ids).
    """
    with open(prose_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    verses = payload.get("verses") if isinstance(payload, dict) else payload
    if not isinstance(verses, list):
        raise GitaIngestionError("Prose JSON must be a list or dict with 'verses' list")

    raw_excluded = excluded_not_in_recension
    if raw_excluded is None and isinstance(payload, dict):
        raw_excluded = payload.get("excluded_not_in_recension") or []
    excluded_set = set(raw_excluded or [])

    db_rows = conn.execute(
        "SELECT id, chapter_or_sarga, verse_num, sanskrit FROM verses WHERE scripture = 'GITA' ORDER BY sequence_order"
    ).fetchall()
    db_map = {r[0]: (int(r[1]), str(r[2]), r[3]) for r in db_rows}

    if len(db_map) != 701:
        raise GitaIngestionError(f"Expected 701 GITA rows in scriptures.db, found {len(db_map)}")

    invalid_excluded = sorted(excluded_set - set(db_map.keys()))
    if invalid_excluded:
        raise GitaIngestionError(f"Unknown verse IDs in excluded_not_in_recension: {invalid_excluded}")

    seen_ids: set[str] = set()
    seen_norm_translations: dict[str, str] = {}
    validated: list[dict] = []

    for item in verses:
        vid = item.get("id")
        ch = item.get("chapter")
        vnum = item.get("verse")
        trans = (item.get("translation") or "").strip()

        if not vid or vid not in db_map:
            raise GitaIngestionError(f"Unknown or missing Gita verse ID: {vid!r}")
        if vid in excluded_set:
            raise GitaIngestionError(f"Verse {vid} listed in both verses and excluded_not_in_recension")
        if vid in seen_ids:
            raise GitaIngestionError(f"Duplicate verse ID in input: {vid}")
        seen_ids.add(vid)

        exp_ch, exp_vnum, sanskrit = db_map[vid]
        if int(ch) != exp_ch or str(vnum) != exp_vnum:
            raise GitaIngestionError(
                f"Coordinate mismatch for {vid}: input=({ch},{vnum}) vs DB=({exp_ch},{exp_vnum})"
            )

        # Content check 1: Non-empty English prose without HTML/scraper noise
        if len(trans) < 15 or not re.search(r"[A-Za-z]{3,}", trans):
            raise GitaIngestionError(f"Empty or non-English prose translation at {vid}")
        if HTML_ARTIFACT_RE.search(trans):
            raise GitaIngestionError(f"HTML/scraper artifact detected in {vid}: {trans[:80]}")

        # Content check 2: Duplicate translation detection across distinct verses
        norm_t = re.sub(r"\s+", " ", trans.lower()).strip()
        if norm_t in seen_norm_translations:
            raise GitaIngestionError(
                f"Duplicate translation text across {seen_norm_translations[norm_t]} and {vid}"
            )
        seen_norm_translations[norm_t] = vid

        # Content check 3: Embedded verse-number mismatch check
        for m_ch, m_v in EMBEDDED_REF_RE.findall(trans):
            if int(m_ch) != exp_ch or str(int(m_v)) != exp_vnum:
                raise GitaIngestionError(
                    f"Embedded verse number ({m_ch}.{m_v}) contradicts {vid} ({exp_ch}.{exp_vnum})"
                )

        # Content check 4: Length-ratio anomaly check
        sn_words = max(len(sanskrit.split()), 1)
        en_words = len(trans.split())
        ratio = en_words / sn_words
        if ratio < 0.5 or ratio > 8.0:
            raise GitaIngestionError(
                f"Length-ratio anomaly at {vid}: sn_words={sn_words}, en_words={en_words}, ratio={ratio:.2f}"
            )

        # Content check 5: Sentinel lexical anchor checks (incl. Ch. 13.1/13.2/13.35)
        if vid in SENTINEL_ANCHORS:
            low = trans.lower()
            if not any(anchor in low for anchor in SENTINEL_ANCHORS[vid]):
                raise GitaIngestionError(
                    f"Sentinel lexical anchor failed at {vid} (possible Chapter 13 or verse shift): {trans[:120]}"
                )

        validated.append({"id": vid, "chapter": exp_ch, "verse": exp_vnum, "translation": trans})

    # Structural check: exact coverage of all non-excluded canonical verses
    expected_ids = set(db_map.keys()) - excluded_set
    missing_ids = sorted(expected_ids - seen_ids)
    if missing_ids:
        raise GitaIngestionError(
            f"Incomplete structural coverage ({len(seen_ids)}/{len(expected_ids)}): missing {missing_ids[:5]}"
        )

    # Generate 36-verse stratified spot-check (2 per chapter: first + mid-chapter)
    by_ch: dict[int, list[dict]] = {}
    for rec in validated:
        by_ch.setdefault(rec["chapter"], []).append(rec)

    spotcheck_lines = ["=== BHAGAVAD GITA 36-VERSE STRATIFIED SPOT-CHECK ==="]
    if excluded_set:
        spotcheck_lines.append(f"Explicitly excluded (not in recension): {sorted(excluded_set)}")
    for ch in range(1, 19):
        ch_list = by_ch[ch]
        picks = [ch_list[0], ch_list[len(ch_list) // 2]]
        for p in picks:
            spotcheck_lines.append(f"[{p['id']}] {p['translation'][:160]}")

    return validated, spotcheck_lines, sorted(excluded_set)


def ingest_gita_prose(
    prose_path: Path,
    manifest_path: Path,
    db_path: Path = DEFAULT_DB_PATH,
    spotcheck_out: Optional[Path] = LOGS_DIR / "gita_spotcheck_report.txt",
    dry_run: bool = False,
    excluded_not_in_recension: Optional[list[str]] = None,
) -> dict:
    """
    Executes Safeguard A + Safeguard B and performs a non-destructive UPDATE on Gita rows
    preserving sanskrit, transliteration, and word_meaning verbatim.
    """
    manifest = validate_manifest(manifest_path, prose_path)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase2a_schema(conn)

    checksum_before = _gita_immutable_checksum(conn)
    validated, spotcheck_lines, excluded_ids = validate_gita_prose(
        conn, prose_path, excluded_not_in_recension=excluded_not_in_recension
    )

    if spotcheck_out is not None:
        spotcheck_out.parent.mkdir(parents=True, exist_ok=True)
        spotcheck_out.write_text("\n".join(spotcheck_lines) + "\n", encoding="utf-8")

    if dry_run:
        conn.close()
        return {
            "dry_run": True,
            "validated_count": len(validated),
            "excluded_not_in_recension": excluded_ids,
            "manifest_id": manifest.manifest_id,
        }

    # Independent Sanskrit vs. Translation provenance:
    # Only promote source_status='edition_verified' and data_status='verified' if scope_target == 'combined'.
    if manifest.scope_target == "combined":
        new_source_status = "edition_verified"
        new_data_status = "verified"
    else:
        new_source_status = "local_present_unverified"
        new_data_status = "unverified"

    with conn:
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
                verified_by = excluded.verified_by,
                verified_at = excluded.verified_at,
                audit_notes = excluded.audit_notes
            """,
            (
                manifest.manifest_id,
                manifest.scripture,
                manifest.scope_target,
                manifest.verification_status,
                manifest.licensing_status,
                1 if manifest.redistribution_cleared else 0,
                manifest.edition_title,
                manifest.translator_or_editor,
                manifest.publisher,
                manifest.publication_year,
                manifest.source_url_or_scan,
                manifest.copyright_jurisdiction_notes,
                str(prose_path.name),
                manifest.input_file_sha256,
                manifest.recorded_by,
                manifest.recorded_at,
                manifest.verified_by,
                manifest.verified_at,
                manifest.audit_notes,
            ),
        )

        for rec in validated:
            conn.execute(
                """
                UPDATE verses
                SET translation = ?,
                    translator = ?,
                    source_status = ?,
                    translation_status = 'verified_prose',
                    data_status = ?,
                    translation_manifest_id = ?
                WHERE id = ? AND scripture = 'GITA'
                """,
                (
                    rec["translation"],
                    manifest.translator_or_editor or "",
                    new_source_status,
                    new_data_status,
                    manifest.manifest_id,
                    rec["id"],
                ),
            )

    checksum_after = _gita_immutable_checksum(conn)
    assert checksum_before == checksum_after, "CRITICAL: Immutable Gita columns were altered!"

    conn.execute("INSERT INTO verses_fts(verses_fts) VALUES('integrity-check')")
    conn.close()

    return {
        "dry_run": False,
        "updated_count": len(validated),
        "excluded_not_in_recension": excluded_ids,
        "manifest_id": manifest.manifest_id,
        "source_status": new_source_status,
        "translation_status": "verified_prose",
        "data_status": new_data_status,
        "immutable_checksum": checksum_after,
    }

