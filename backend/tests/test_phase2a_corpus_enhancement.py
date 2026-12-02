"""
Phase 2A Corpus Enhancement Acceptance Tests.
All mutating tests run strictly on isolated temporary SQLite copies so live
scriptures.db verses rows remain completely untouched prior to Batch 4.
"""

import csv
import hashlib
import json
import shutil
import sqlite3
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

from corpus_schema import DEFAULT_DB_PATH, ensure_phase2a_schema
from ingest_corpus import BlockedCorpusError, ingest_shukla_yajur_veda
from retriever import HybridRetriever, RetrievedCandidate
from rag_service import RagService
from scripts.apply_mbh_review import ReviewIntegrityError, apply_mbh_review
from scripts.export_mbh_review import export_mbh_review
from scripts.ingest_gita_prose import GitaIngestionError, ingest_gita_prose


@pytest.fixture
def isolated_db(tmp_path: Path) -> Path:
    """Creates a clean WAL-safe SQLite copy of scriptures.db for isolated testing."""
    dst = tmp_path / "scriptures_test.db"
    src_conn = sqlite3.connect(DEFAULT_DB_PATH)
    dst_conn = sqlite3.connect(dst)
    src_conn.backup(dst_conn)
    src_conn.close()
    ensure_phase2a_schema(dst_conn)
    dst_conn.close()
    return dst


def _build_valid_gita_fixture(db_path: Path, tmp_path: Path) -> tuple[Path, Path]:
    """Generates a deterministic 701-verse fixture dataset + cleared manifest for isolated tests."""
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT id, chapter_or_sarga, verse_num, sanskrit, word_meaning FROM verses WHERE scripture = 'GITA' ORDER BY sequence_order"
    ).fetchall()
    conn.close()

    anchor_texts = {
        "GITA_01_001": "Dhritarashtra asked Sanjaya what his sons and Pandu's sons did at Kurukshetra.",
        "GITA_02_047": "You have a right to action alone, never to the fruits of action.",
        "GITA_06_035": "Undoubtedly the mind is restless, yet it is controlled by practice and detachment.",
        "GITA_11_012": "If the splendour of a thousand suns were to blaze forth simultaneously in the sky.",
        "GITA_13_001": "Arjuna inquired about Prakriti and Purusha, the field and the knower of the field.",
        "GITA_13_002": "This body, O Kaunteya, is called the field, and he who knows it is the knower.",
        "GITA_13_035": "Those who discern the distinction between field and knower attain supreme liberation.",
        "GITA_18_066": "Abandoning all dharmas, take refuge in Me alone; I will liberate you from all sins.",
    }

    verses_payload = []
    for vid, ch, vnum, skt, wm in rows:
        if vid in anchor_texts:
            tr = anchor_texts[vid]
        else:
            # Distinct, realistic-length prose per verse referencing no mismatched verse numbers
            tr = f"In this sacred teaching of the Gita, Arjuna learns wisdom regarding {vid.lower().replace('_', ' ')} and steadfast duty."
        verses_payload.append(
            {
                "id": vid,
                "chapter": int(ch),
                "verse": int(vnum),
                "edition_verse_ref": f"{ch}.{vnum}",
                "translation": tr,
            }
        )

    prose_path = tmp_path / "gita_prose_verified.json"
    prose_path.write_text(json.dumps({"edition_id": "test_pd_1909", "verses": verses_payload}, indent=2), encoding="utf-8")
    sha = hashlib.sha256(prose_path.read_bytes()).hexdigest()

    manifest = {
        "manifest_id": "gita_test_pd_1909_v1",
        "scripture": "GITA",
        "scope_target": "english_translation",
        "verification_status": "verified",
        "licensing_status": "cleared_public_domain",
        "redistribution_cleared": True,
        "edition_title": "Srimad-Bhagavad-Gita (Test PD Edition)",
        "translator_or_editor": "Swami Swarupananda (1909 PD Test)",
        "publisher": "Advaita Ashrama",
        "publication_year": 1909,
        "source_url_or_scan": "https://archive.org/details/test-gita-1909",
        "copyright_jurisdiction_notes": "Public domain in India (death 1906 + 60y) and US (pre-1931).",
        "input_file_path": prose_path.name,
        "input_file_sha256": sha,
        "recorded_by": "test_harness",
        "recorded_at": "2026-11-26T08:00:00+00:00",
        "verified_by": "human_reviewer_test",
        "verified_at": "2026-11-26T08:05:00+00:00",
        "audit_notes": "Test verified prose manifest",
    }
    manifest_path = tmp_path / "gita_prose_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return prose_path, manifest_path


# --- BATCH 1 TESTS ---

def test_phase2a_provenance_manifest_and_ramayana_audit_only(isolated_db: Path):
    conn = sqlite3.connect(isolated_db)
    conn.row_factory = sqlite3.Row

    # Ramayana audit_only manifest must exist in live DB copy with redistribution_cleared=0
    ram_m = conn.execute(
        "SELECT * FROM corpus_provenance_manifests WHERE manifest_id = 'ramayana_local_json_audit_v1'"
    ).fetchone()
    assert ram_m is not None
    assert ram_m["verification_status"] == "audit_only"
    assert ram_m["licensing_status"] == "unknown_unverified"
    assert ram_m["redistribution_cleared"] == 0
    assert ram_m["verified_by"] is None
    assert ram_m["verified_at"] is None

    # DB constraint must reject a 'verified' manifest with redistribution_cleared=0
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO corpus_provenance_manifests (
                manifest_id, scripture, scope_target, verification_status, licensing_status,
                redistribution_cleared, input_file_sha256, recorded_by, recorded_at
            ) VALUES ('bad_m', 'GITA', 'english_translation', 'verified', 'unknown_unverified', 0, 'abc', 'u', '2026-11-26T00:00:00Z')
            """
        )

    # Ramayana row counts untouched & Shukla Yajur Veda blocked
    ram_total = conn.execute("SELECT count(*) FROM verses WHERE scripture = 'RAMAYANA'").fetchone()[0]
    assert ram_total == 23402
    assert conn.execute("SELECT count(*) FROM verses WHERE scripture = 'SHUKLA_YAJUR_VEDA'").fetchone()[0] == 0
    with pytest.raises(BlockedCorpusError):
        ingest_shukla_yajur_veda(conn, data_path=None)
    conn.close()


# --- BATCH 2 TESTS ---

def test_phase2a_gita_manifest_and_dual_validation_gates(isolated_db: Path, tmp_path: Path):
    prose_path, manifest_path = _build_valid_gita_fixture(isolated_db, tmp_path)

    # 1. Uncleared licensing must fail Safeguard A
    bad_m = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad_m["redistribution_cleared"] = False
    bad_m["licensing_status"] = "pending_clearance"
    bad_m["verification_status"] = "pending_review"
    bad_m["verified_by"] = None
    bad_m["verified_at"] = None
    bad_m_path = tmp_path / "bad_manifest.json"
    bad_m_path.write_text(json.dumps(bad_m), encoding="utf-8")
    with pytest.raises(GitaIngestionError, match="verification_status"):
        ingest_gita_prose(prose_path, bad_m_path, db_path=isolated_db, spotcheck_out=None)

    # 2. Tampered SHA-256 must fail Safeguard A
    bad_sha_m = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad_sha_m["input_file_sha256"] = "0" * 64
    bad_sha_path = tmp_path / "bad_sha.json"
    bad_sha_path.write_text(json.dumps(bad_sha_m), encoding="utf-8")
    with pytest.raises(GitaIngestionError, match="SHA-256 mismatch"):
        ingest_gita_prose(prose_path, bad_sha_path, db_path=isolated_db, spotcheck_out=None)

    # 3. 700-verse (missing GITA_13_001) must fail Safeguard B structural gate
    data_700 = json.loads(prose_path.read_text(encoding="utf-8"))
    data_700["verses"] = [v for v in data_700["verses"] if v["id"] != "GITA_13_001"]
    p700 = tmp_path / "gita_700.json"
    p700.write_text(json.dumps(data_700), encoding="utf-8")
    m700 = json.loads(manifest_path.read_text(encoding="utf-8"))
    m700["input_file_sha256"] = hashlib.sha256(p700.read_bytes()).hexdigest()
    m700_path = tmp_path / "m700.json"
    m700_path.write_text(json.dumps(m700), encoding="utf-8")
    with pytest.raises(GitaIngestionError, match="700/701"):
        ingest_gita_prose(p700, m700_path, db_path=isolated_db, spotcheck_out=None)

    # 4. Duplicate translation across distinct verses must fail Safeguard B content gate
    data_dup = json.loads(prose_path.read_text(encoding="utf-8"))
    data_dup["verses"][1]["translation"] = data_dup["verses"][0]["translation"]
    pdup = tmp_path / "gita_dup.json"
    pdup.write_text(json.dumps(data_dup), encoding="utf-8")
    mdup = json.loads(manifest_path.read_text(encoding="utf-8"))
    mdup["input_file_sha256"] = hashlib.sha256(pdup.read_bytes()).hexdigest()
    mdup_path = tmp_path / "mdup.json"
    mdup_path.write_text(json.dumps(mdup), encoding="utf-8")
    with pytest.raises(GitaIngestionError, match="Duplicate translation"):
        ingest_gita_prose(pdup, mdup_path, db_path=isolated_db, spotcheck_out=None)


def test_phase2a_gita_independent_provenance_and_fts5_sync(isolated_db: Path, tmp_path: Path):
    prose_path, manifest_path = _build_valid_gita_fixture(isolated_db, tmp_path)
    spot_path = tmp_path / "spotcheck.txt"

    res = ingest_gita_prose(prose_path, manifest_path, db_path=isolated_db, spotcheck_out=spot_path)
    assert res["updated_count"] == 701
    # Translation is verified_prose, while Sanskrit source remains local_present_unverified & data_status='unverified'
    assert res["translation_status"] == "verified_prose"
    assert res["source_status"] == "local_present_unverified"
    assert res["data_status"] == "unverified"
    assert spot_path.exists() and "GITA_01_001" in spot_path.read_text(encoding="utf-8")

    conn = sqlite3.connect(isolated_db)
    conn.row_factory = sqlite3.Row
    g247 = conn.execute("SELECT * FROM verses WHERE id = 'GITA_02_047'").fetchone()
    assert g247["translation_status"] == "verified_prose"
    assert g247["source_status"] == "local_present_unverified"
    assert g247["data_status"] == "unverified"
    assert g247["translation_manifest_id"] == "gita_test_pd_1909_v1"
    assert len(g247["word_meaning"]) > 0

    # FTS5 must index the newly added English prose translation automatically via verses_au
    fts_hits = conn.execute(
        "SELECT id FROM verses_fts WHERE verses_fts MATCH '\"liberated\" OR \"liberate\"' AND scripture = 'GITA'"
    ).fetchall()
    assert any(r[0] == "GITA_18_066" for r in fts_hits)
    conn.close()


def test_phase2a_mbh_review_checksum_idempotency_and_licensing_separation(isolated_db: Path, tmp_path: Path):
    csv_path = tmp_path / "mbh_review.csv"
    man_path = tmp_path / "mbh_review.manifest.json"
    audit_path = tmp_path / "mbh_audit.jsonl"

    manifest = export_mbh_review(db_path=isolated_db, out_csv=csv_path, out_manifest=man_path)
    assert manifest["expected_row_count"] == 93

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 93

    # 1. Altered candidate_translation without matching manifest checksum must be rejected
    tampered_csv = tmp_path / "tampered.csv"
    tampered_rows = [dict(r) for r in rows]
    tampered_rows[0]["candidate_translation"] = "Altered text!"
    with open(tampered_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(tampered_rows)
    with pytest.raises(ReviewIntegrityError, match="checksum mismatch"):
        apply_mbh_review(tampered_csv, man_path, db_path=isolated_db, audit_jsonl_path=audit_path)

    # 2. Missing row must be rejected
    short_csv = tmp_path / "short.csv"
    with open(short_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows[:-1])
    with pytest.raises(ReviewIntegrityError, match="Row count mismatch"):
        apply_mbh_review(short_csv, man_path, db_path=isolated_db, audit_jsonl_path=audit_path)

    # 3. Approve row 0 WITHOUT cleared manifest (alignment approved, licensing NOT cleared -> held at unverified_aligned)
    #    Approve row 1 WITH cleared manifest -> promoted to verified_prose
    #    Reject row 2 -> reverted to translation='', missing, sanskrit_only
    conn = sqlite3.connect(isolated_db)
    conn.execute(
        """
        INSERT INTO corpus_provenance_manifests (
            manifest_id, scripture, scope_target, verification_status, licensing_status,
            redistribution_cleared, edition_title, translator_or_editor, publisher,
            publication_year, source_url_or_scan, copyright_jurisdiction_notes,
            input_file_sha256, recorded_by, recorded_at, verified_by, verified_at
        ) VALUES (
            'mbh_dutt_pd_test', 'MAHABHARATA', 'english_translation', 'verified', 'cleared_public_domain',
            1, 'Mahabharata (Dutt)', 'M.N. Dutt', 'Elysium Press', 1895,
            'https://archive.org/details/test-dutt', 'PD India & US',
            'dummysha', 'test', '2026-11-26T00:00:00Z', 'reviewer', '2026-11-26T00:00:00Z'
        )
        """
    )
    conn.commit()
    conn.close()

    rows[0]["review_status"] = "approved"
    rows[0]["reviewer"] = "phani"
    rows[0]["reviewed_at"] = "2026-11-26T08:15:00+00:00"
    rows[0]["source_evidence"] = "Checked Sanskrit against Dutt Adi Parva"

    rows[1]["review_status"] = "approved"
    rows[1]["translation_manifest_id"] = "mbh_dutt_pd_test"
    rows[1]["reviewer"] = "phani"
    rows[1]["reviewed_at"] = "2026-11-26T08:16:00+00:00"
    rows[1]["source_evidence"] = "Checked Sanskrit against Dutt + cleared manifest"

    rows[2]["review_status"] = "rejected"
    rows[2]["reviewer"] = "phani"
    rows[2]["reviewed_at"] = "2026-11-26T08:17:00+00:00"
    rows[2]["source_evidence"] = "Paraphrase mismatch"

    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    stats1 = apply_mbh_review(csv_path, man_path, db_path=isolated_db, audit_jsonl_path=audit_path)
    assert stats1 == {
        "pending_unverified": 90,
        "idempotent_skipped": 0,
        "approved_promoted": 1,
        "approved_held_licensing": 1,
        "rejected_reverted": 1,
    }

    # 4. Idempotent re-run must skip all 3 decided rows and write 0 new review rows
    stats2 = apply_mbh_review(csv_path, man_path, db_path=isolated_db, audit_jsonl_path=audit_path)
    assert stats2["idempotent_skipped"] == 3
    assert stats2["approved_promoted"] == 0

    conn = sqlite3.connect(isolated_db)
    conn.row_factory = sqlite3.Row
    v0 = conn.execute("SELECT translation_status, data_status FROM verses WHERE id = ?", (rows[0]["verse_id"],)).fetchone()
    v1 = conn.execute("SELECT translation_status, data_status FROM verses WHERE id = ?", (rows[1]["verse_id"],)).fetchone()
    v2 = conn.execute("SELECT translation, translation_status, data_status FROM verses WHERE id = ?", (rows[2]["verse_id"],)).fetchone()
    assert v0["translation_status"] == "unverified_aligned"
    assert v1["translation_status"] == "verified_prose"
    assert v1["data_status"] == "unverified"  # Sanskrit source still local_present_unverified
    assert v2["translation"] == "" and v2["translation_status"] == "missing" and v2["data_status"] == "sanskrit_only"

    # 5. Append-only triggers must forbid UPDATE/DELETE on alignment_reviews
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("UPDATE alignment_reviews SET review_status = 'rejected' WHERE verse_id = ?", (rows[0]["verse_id"],))
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("DELETE FROM alignment_reviews WHERE verse_id = ?", (rows[0]["verse_id"],))
    conn.close()


# --- BATCH 3 TESTS ---

def test_phase2a_evidence_gate_local_prose_capped_and_primary_citation_bounded(isolated_db: Path, tmp_path: Path):
    """
    Verifies:
    1. Calibrated T_low/T_high thresholds remain unchanged from Phase 1.5 values.
    2. local_prose_unverified, word_gloss_only, unverified_aligned, and missing are strictly capped at limited_evidence.
    3. verified_prose qualifies for 'supported' ONLY when primary_citation itself is verified_prose,
       links to a verified + redistribution_cleared=1 manifest, and meets T_high.
    4. Even if candidates[0] is verified_prose, selecting a word_gloss_only primary_citation caps status at limited_evidence.
    """
    prose_path, manifest_path = _build_valid_gita_fixture(isolated_db, tmp_path)
    ingest_gita_prose(prose_path, manifest_path, db_path=isolated_db, spotcheck_out=None)

    retriever = HybridRetriever(db_path=isolated_db)
    rag = RagService(retriever=retriever, db_path=isolated_db)

    # 1. Thresholds untouched
    assert rag.thresholds["english_conceptual"]["dense_t_low"] == 0.294
    assert rag.thresholds["english_conceptual"]["dense_t_high"] == 0.432

    # 2. Ramayana local_prose_unverified MUST be capped at limited_evidence even with high dense_cosine
    mock_ram_gemini = MagicMock()
    mock_ram_resp = MagicMock()
    mock_ram_resp.text = (
        '{"answer": "Rama is dharma personified.", '
        '"primary_verse_id": "RAM_03_037_013", '
        '"selected_verse_ids": ["RAM_03_037_013"], '
        '"key_learnings": ["Uphold truth"], '
        '"evidence_synthesis": "From Ramayana 3.37.13."}'
    )
    mock_ram_gemini.models.generate_content.return_value = mock_ram_resp
    rag.client = mock_ram_gemini
    rag.retriever.retrieve = MagicMock(return_value=[
        RetrievedCandidate(
            id="RAM_03_037_013",
            scripture="RAMAYANA",
            source_reference="Ramayana, Aranya Kanda Sarga 37, Shloka 13",
            sanskrit="रामो विग्रहवान् धर्मस्साधुस्सत्यपराक्रमः।",
            translation="Rama is dharma personified, virtuous and of true prowess.",
            source_status="local_present_unverified",
            translation_status="local_prose_unverified",
            data_status="unverified",
            dense_cosine=0.75,
            dense_rank=1,
            fts_rank=1,
            fts_bm25=-12.0,
            rrf_score=0.032,
        )
    ])
    ram_out = rag.answer_query("Rama dharma", chat_id="t_ram", text_type="RAMAYANA")
    assert ram_out.primary_citation is not None
    assert ram_out.primary_citation.translation_status == "local_prose_unverified"
    assert ram_out.status == "limited_evidence"
    assert ram_out.evidence_status == "limited_evidence"

    # 3. Verified Gita prose + cleared manifest + high score -> 'supported'
    #    with independent translator/manifest metadata & source_status='local_present_unverified'
    mock_gita_gemini = MagicMock()
    mock_gita_resp = MagicMock()
    mock_gita_resp.text = (
        '{"answer": "You have a right to action alone, never to the fruits of action.", '
        '"primary_verse_id": "GITA_02_047", '
        '"selected_verse_ids": ["GITA_02_047"], '
        '"key_learnings": ["Focus on duty"], '
        '"evidence_synthesis": "Gita 2.47."}'
    )
    mock_gita_gemini.models.generate_content.return_value = mock_gita_resp
    rag.client = mock_gita_gemini
    rag.retriever.retrieve = MagicMock(return_value=[
        RetrievedCandidate(
            id="GITA_02_047",
            scripture="GITA",
            source_reference="Bhagavad Gita 2.47",
            sanskrit="कर्मण्येवाधिकारस्ते मा फलेषु कदाचन।",
            translation="You have a right to action alone, never to the fruits of action.",
            source_status="local_present_unverified",
            translation_status="verified_prose",
            data_status="unverified",
            dense_cosine=0.65,
            dense_rank=1,
            fts_rank=1,
            fts_bm25=-10.0,
            rrf_score=0.032,
        )
    ])
    gita_out = rag.answer_query("right to action without fruits", chat_id="t_gita", text_type="GITA")
    assert gita_out.status == "supported"
    assert gita_out.primary_citation.id == "GITA_02_047"
    assert gita_out.primary_citation.translator == "Swami Swarupananda (1909 PD Test)"
    assert gita_out.primary_citation.translation_manifest_id == "gita_test_pd_1909_v1"
    assert gita_out.primary_citation.source_status == "local_present_unverified"

    # 4. Mixed-status candidate list: candidates[0] is verified_prose, but primary_citation is word_gloss_only -> limited_evidence
    conn = sqlite3.connect(isolated_db)
    conn.execute(
        "UPDATE verses SET translation = '', translation_status = 'word_gloss_only', "
        "data_status = 'unverified', translation_manifest_id = NULL WHERE id = 'GITA_02_048'"
    )
    conn.commit()
    conn.close()

    mock_mixed_resp = MagicMock()
    mock_mixed_resp.text = (
        '{"answer": "In Bhagavad Gita 2.48 (GITA_02_048), remain steadfast in yoga.", '
        '"primary_verse_id": "GITA_02_048", '
        '"selected_verse_ids": ["GITA_02_047", "GITA_02_048"], '
        '"key_learnings": ["Stay balanced"], '
        '"evidence_synthesis": "Gita 2.48."}'
    )
    mock_gita_gemini.models.generate_content.return_value = mock_mixed_resp
    rag.retriever.retrieve = MagicMock(return_value=[
        RetrievedCandidate(
            id="GITA_02_047",
            scripture="GITA",
            source_reference="Bhagavad Gita 2.47",
            sanskrit="कर्मण्येवाधिकारस्ते",
            translation="You have a right to action alone.",
            source_status="local_present_unverified",
            translation_status="verified_prose",
            data_status="unverified",
            dense_cosine=0.70,
            dense_rank=1,
        ),
        RetrievedCandidate(
            id="GITA_02_048",
            scripture="GITA",
            source_reference="Bhagavad Gita 2.48",
            sanskrit="योगस्थः कुरु कर्माणि",
            word_meaning="yoga-sthaḥ—steadfast in yoga",
            translation="",
            source_status="local_present_unverified",
            translation_status="word_gloss_only",
            data_status="unverified",
            dense_cosine=0.68,
            dense_rank=2,
        ),
    ])
    mixed_out = rag.answer_query("steadfast in yoga", chat_id="t_mixed", text_type="GITA")
    assert mixed_out.primary_citation.id == "GITA_02_048"
    assert mixed_out.status == "limited_evidence"
