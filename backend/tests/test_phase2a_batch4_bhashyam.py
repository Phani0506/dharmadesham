"""
Phase 2A Batch 4 (Batch 1) Unit Tests:
- Additive commentaries schema, CHECK constraints, and foreign-key enforcement
- External-content commentaries_fts synchronization triggers (INSERT, UPDATE, DELETE)
- Explicit 700-verse Shankara recension ingestion (excluding GITA_13_001) + negative shift/missing checks
All tests run strictly on isolated temporary SQLite fixtures.
"""

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

from corpus_schema import DEFAULT_DB_PATH, CommentaryRecord, ensure_phase2a_schema
from scripts.ingest_gita_prose import GitaIngestionError, ingest_gita_prose


@pytest.fixture
def isolated_b4_db(tmp_path: Path) -> Path:
    dst = tmp_path / "scriptures_b4_test.db"
    src_conn = sqlite3.connect(DEFAULT_DB_PATH)
    dst_conn = sqlite3.connect(dst)
    src_conn.backup(dst_conn)
    src_conn.close()
    ensure_phase2a_schema(dst_conn)
    dst_conn.close()
    return dst


def _insert_cleared_test_manifest(conn: sqlite3.Connection, manifest_id: str, sha: str = "a" * 64):
    conn.execute(
        """
        INSERT INTO corpus_provenance_manifests (
            manifest_id, scripture, scope_target, verification_status, licensing_status,
            redistribution_cleared, edition_title, translator_or_editor, publisher,
            publication_year, source_url_or_scan, copyright_jurisdiction_notes,
            input_file_sha256, recorded_by, recorded_at, verified_by, verified_at
        ) VALUES (
            ?, 'GITA', 'english_translation', 'verified', 'cleared_public_domain',
            1, 'The Bhagavad-Gita with Commentary of Sri Sankaracharya (1901)',
            'Alladi Mahadeva Sastri', 'G. T. A. Printing Works, Mysore', 1901,
            'https://archive.org/details/bhagavadgitawith00maharich',
            'Test fixture manifest only', ?, 'test', '2026-12-02T00:00:00Z',
            'test_verifier', '2026-12-02T00:00:00Z'
        )
        """,
        (manifest_id, sha),
    )


def _build_700_verse_shankara_fixture(db_path: Path, tmp_path: Path, declare_exclusion: bool = True):
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT id, chapter_or_sarga, verse_num FROM verses WHERE scripture = 'GITA' ORDER BY sequence_order"
    ).fetchall()
    conn.close()

    anchors = {
        "GITA_01_001": "Dhritarashtra said: What did Pandu's sons and mine do at Kurukshetra?",
        "GITA_02_047": "Thy concern is with action alone, never with the fruits of action.",
        "GITA_06_035": "Without doubt the mind is restless, yet controlled by practice and detachment.",
        "GITA_11_012": "If the splendour of a thousand suns were to rise at once in the sky.",
        "GITA_13_002": "This, the body, O son of Kunti, is called Kshetra; he who knows it is Kshetrajna.",
        "GITA_13_035": "Those who perceive the distinction between field and knower attain the Supreme.",
        "GITA_18_066": "Abandoning all dharmas, take refuge in Me alone; I will liberate you from all sins.",
    }

    verses_payload = []
    for vid, ch, vnum in rows:
        if vid == "GITA_13_001":
            continue
        ed_ref = f"13.{int(vnum) - 1}" if int(ch) == 13 else f"{ch}.{vnum}"
        tr = anchors.get(
            vid,
            f"In this teaching of the Gita, Sri Krishna expounds steadfast duty for {vid.lower().replace('_', ' ')}.",
        )
        verses_payload.append(
            {
                "id": vid,
                "chapter": int(ch),
                "verse": int(vnum),
                "edition_verse_ref": ed_ref,
                "translation": tr,
            }
        )

    payload = {"edition_id": "sastri_1901_test", "verses": verses_payload}
    if declare_exclusion:
        payload["excluded_not_in_recension"] = ["GITA_13_001"]

    prose_path = tmp_path / "gita_700_sastri.json"
    prose_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    sha = hashlib.sha256(prose_path.read_bytes()).hexdigest()

    manifest = {
        "manifest_id": "gita_sastri_1901_test_v1",
        "scripture": "GITA",
        "scope_target": "english_translation",
        "verification_status": "verified",
        "licensing_status": "cleared_public_domain",
        "redistribution_cleared": True,
        "edition_title": "The Bhagavad-Gita with Commentary of Sri Sankaracharya (1901)",
        "translator_or_editor": "Alladi Mahadeva Sastri",
        "publisher": "G. T. A. Printing Works, Mysore",
        "publication_year": 1901,
        "source_url_or_scan": "https://archive.org/details/bhagavadgitawith00maharich",
        "copyright_jurisdiction_notes": "Test fixture manifest only",
        "input_file_path": prose_path.name,
        "input_file_sha256": sha,
        "recorded_by": "test",
        "recorded_at": "2026-12-02T00:00:00Z",
        "verified_by": "test_verifier",
        "verified_at": "2026-12-02T00:00:00Z",
    }
    manifest_path = tmp_path / "gita_700_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return prose_path, manifest_path


def test_b4_commentaries_schema_multiple_passages_and_fts5_triggers(isolated_b4_db: Path):
    conn = sqlite3.connect(isolated_b4_db)
    conn.execute("PRAGMA foreign_keys = ON")
    _insert_cleared_test_manifest(conn, "sastri_1901_bhashyam_test")

    records = [
        CommentaryRecord(
            id="COMM_GITA_00_INTRO_SHANKARA_01",
            scripture="GITA",
            chapter_or_sarga=0,
            verse_id=None,
            covered_verse_ids="[]",
            granularity="work_intro",
            content_type="bhashyam_translation",
            original_author="Adi Shankaracharya",
            work_title="Bhagavad Gita Bhashyam",
            translator="Alladi Mahadeva Sastri",
            text="Narayana is beyond the Avyakta; from the Avyakta the Mundane Egg is born.",
            edition_reference="Mysore 1901 2nd ed., Introduction, p. 1",
            page_start=1,
            page_end=6,
            sequence_order=1,
            manifest_id="sastri_1901_bhashyam_test",
            translation_status="verified_prose",
        ),
        CommentaryRecord(
            id="COMM_GITA_02_047_SHANKARA_01",
            scripture="GITA",
            chapter_or_sarga=2,
            verse_id="GITA_02_047",
            covered_verse_ids='["GITA_02_047"]',
            granularity="verse",
            content_type="bhashyam_translation",
            original_author="Adi Shankaracharya",
            work_title="Bhagavad Gita Bhashyam",
            translator="Alladi Mahadeva Sastri",
            text="Thy right is to work alone, never to the fruits of action.",
            edition_reference="Mysore 1901 2nd ed., Disc. II, p. 45",
            page_start=45,
            page_end=45,
            sequence_order=2,
            manifest_id="sastri_1901_bhashyam_test",
            translation_status="verified_prose",
        ),
        CommentaryRecord(
            id="COMM_GITA_02_047_ANANDAGIRI_01",
            scripture="GITA",
            chapter_or_sarga=2,
            verse_id="GITA_02_047",
            covered_verse_ids='["GITA_02_047"]',
            granularity="footnote",
            content_type="sub_commentary_translation",
            original_author="Anandagiri",
            work_title="Anandagiri Tika",
            translator="Alladi Mahadeva Sastri",
            text="That is, one must not act with desire for karmic fruit (A).",
            edition_reference="Mysore 1901 2nd ed., Disc. II, p. 45 fn.",
            page_start=45,
            page_end=45,
            sequence_order=3,
            manifest_id="sastri_1901_bhashyam_test",
            translation_status="verified_prose",
        ),
    ]

    with conn:
        for r in records:
            conn.execute(
                """
                INSERT INTO commentaries (
                    id, scripture, chapter_or_sarga, verse_id, covered_verse_ids,
                    granularity, content_type, tradition_or_school, original_author,
                    work_title, translator, language, text, text_norm, edition_reference,
                    page_start, page_end, sequence_order, manifest_id,
                    source_status, translation_status, data_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    r.id, r.scripture, r.chapter_or_sarga, r.verse_id, r.covered_verse_ids,
                    r.granularity, r.content_type, r.tradition_or_school, r.original_author,
                    r.work_title, r.translator, r.language, r.text, r.text_norm, r.edition_reference,
                    r.page_start, r.page_end, r.sequence_order, r.manifest_id,
                    r.source_status, r.translation_status, r.data_status,
                ),
            )

    # Verify INSERT trigger + FTS5 match + integrity check
    hits = conn.execute(
        "SELECT id FROM commentaries_fts WHERE commentaries_fts MATCH '\"Avyakta\"'"
    ).fetchall()
    assert [h[0] for h in hits] == ["COMM_GITA_00_INTRO_SHANKARA_01"]

    # Verify multiple passages linked to GITA_02_047
    g247_comms = conn.execute(
        "SELECT content_type, original_author FROM commentaries WHERE verse_id = 'GITA_02_047' ORDER BY sequence_order"
    ).fetchall()
    assert g247_comms == [
        ("bhashyam_translation", "Adi Shankaracharya"),
        ("sub_commentary_translation", "Anandagiri"),
    ]

    # Verify UPDATE trigger
    with conn:
        conn.execute(
            "UPDATE commentaries SET text = 'Updated karmic fruit gloss (A).' WHERE id = 'COMM_GITA_02_047_ANANDAGIRI_01'"
        )
    upd_hits = conn.execute(
        "SELECT id FROM commentaries_fts WHERE commentaries_fts MATCH '\"Updated\"'"
    ).fetchall()
    assert [h[0] for h in upd_hits] == ["COMM_GITA_02_047_ANANDAGIRI_01"]

    # Verify DELETE trigger + FTS5 integrity
    with conn:
        conn.execute("DELETE FROM commentaries WHERE id = 'COMM_GITA_02_047_ANANDAGIRI_01'")
    assert conn.execute("SELECT count(*) FROM commentaries_fts").fetchone()[0] == 2
    conn.execute("INSERT INTO commentaries_fts(commentaries_fts) VALUES('integrity-check')")

    # Negative: invalid content_type & invalid FK manifest_id must fail
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO commentaries (
                id, scripture, granularity, content_type, original_author, work_title,
                text, edition_reference, sequence_order, manifest_id
            ) VALUES ('BAD_1', 'GITA', 'verse', 'invalid_type', 'A', 'W', 'T', 'Ref', 1, 'sastri_1901_bhashyam_test')
            """
        )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO commentaries (
                id, scripture, granularity, content_type, original_author, work_title,
                text, edition_reference, sequence_order, manifest_id
            ) VALUES ('BAD_2', 'GITA', 'verse', 'editorial_note', 'A', 'W', 'T', 'Ref', 1, 'nonexistent_manifest')
            """
        )
    conn.close()


def test_b4_gita_700_verse_shankara_recension_exclusion_and_negative_gates(isolated_b4_db: Path, tmp_path: Path):
    # 1. Negative: 700 verses WITHOUT explicit excluded_not_in_recension must FAIL
    p_no_excl, m_no_excl = _build_700_verse_shankara_fixture(isolated_b4_db, tmp_path, declare_exclusion=False)
    with pytest.raises(GitaIngestionError, match="700/701"):
        ingest_gita_prose(p_no_excl, m_no_excl, db_path=isolated_b4_db, spotcheck_out=None)

    # 2. Positive: 700 verses WITH explicit excluded_not_in_recension=["GITA_13_001"] succeeds
    p_ok, m_ok = _build_700_verse_shankara_fixture(isolated_b4_db, tmp_path, declare_exclusion=True)
    res = ingest_gita_prose(p_ok, m_ok, db_path=isolated_b4_db, spotcheck_out=None)
    assert res["updated_count"] == 700
    assert res["excluded_not_in_recension"] == ["GITA_13_001"]

    conn = sqlite3.connect(isolated_b4_db)
    conn.row_factory = sqlite3.Row
    v13_1 = conn.execute("SELECT translation, translation_status, translation_manifest_id FROM verses WHERE id = 'GITA_13_001'").fetchone()
    v13_2 = conn.execute("SELECT translation, translation_status, translation_manifest_id FROM verses WHERE id = 'GITA_13_002'").fetchone()
    assert v13_1["translation"] == ""
    assert v13_1["translation_status"] == "word_gloss_only"
    assert v13_1["translation_manifest_id"] is None
    assert "body" in v13_2["translation"].lower()
    assert v13_2["translation_status"] == "verified_prose"
    assert v13_2["translation_manifest_id"] == "gita_sastri_1901_test_v1"
    conn.close()

