"""
Isolated unit tests for Phase 2A Batch 4 — Batch 2 scripts:
  - backend/scripts/ocr_sastri_1901.py
  - backend/scripts/parse_sastri_1901.py

Runs cleanly inside the main production `backend/venv` pytest suite without
requiring `surya` to be installed or touching `backend/scriptures.db`.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ocr_sastri_1901 as ocr_mod
import parse_sastri_1901 as parse_mod


def _make_dummy_pdf(tmp_path: Path, content: bytes = b"%PDF-1.4 dummy sastri 1901") -> tuple[Path, str]:
    pdf_path = tmp_path / "dummy.pdf"
    pdf_path.write_bytes(content)
    sha = hashlib.sha256(content).hexdigest()
    return pdf_path, sha


def _fake_ocr_fn(printed_page: int, pdf_idx0: int, dpi: int) -> Dict[str, Any]:
    return {
        "page_width_px": 1600,
        "page_height_px": 2550,
        "raw_text": f"Sample line on page {printed_page}",
        "text_lines": [
            {
                "text": f"Sample line on page {printed_page}",
                "bbox": [80.0, 300.0, 1480.0, 350.0],
                "confidence": 0.995,
            }
        ],
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1-mock",
        "warnings": [],
    }


def test_b4_b2_printed_to_pdf_mapping_and_boundaries():
    """Printed body pages 1..479 map explicitly via +27 (0-based) / +28 (1-based)."""
    assert ocr_mod.printed_page_to_pdf_indices(1) == (28, 29)
    assert ocr_mod.printed_page_to_pdf_indices(17) == (44, 45)
    assert ocr_mod.printed_page_to_pdf_indices(27) == (54, 55)
    assert ocr_mod.printed_page_to_pdf_indices(277) == (304, 305)
    assert ocr_mod.printed_page_to_pdf_indices(278) == (305, 306)
    assert ocr_mod.printed_page_to_pdf_indices(479) == (506, 507)

    with pytest.raises(ValueError):
        ocr_mod.printed_page_to_pdf_indices(0)
    with pytest.raises(ValueError):
        ocr_mod.printed_page_to_pdf_indices(480)

    def _mock_label_lookup(idx0: int) -> str:
        printed = idx0 - 27
        if printed == 1:
            return ""  # Unnumbered Introduction opener
        return str(printed)

    manifest = ocr_mod.build_page_mapping_manifest(
        pdf_path=None,
        pdf_sha256="abc123",
        label_lookup=_mock_label_lookup,
        total_pdf_pages=514,
    )
    assert manifest["summary"]["total_body_pages"] == 479
    assert manifest["summary"]["verified_pages"] == 479
    assert manifest["pages"][0]["printed_page"] == 1
    assert manifest["pages"][0]["pdf_index_0based"] == 28
    assert manifest["pages"][0]["pdf_page_1based"] == 29
    assert manifest["pages"][0]["verification_status"] == "verified_anchor"
    assert manifest["pages"][-1]["printed_page"] == 479
    assert manifest["pages"][-1]["pdf_index_0based"] == 506
    assert manifest["pages"][-1]["pdf_page_1based"] == 507
    assert manifest["pages"][-1]["pdf_page_label"] == "479"


def test_b4_b2_sha256_verification_and_lazy_surya_import(tmp_path: Path):
    """SHA-256 mismatch aborts before OCR; importing modules never loads surya."""
    assert "surya" not in sys.modules
    pdf_path, sha = _make_dummy_pdf(tmp_path)
    assert ocr_mod.verify_pdf_sha256(pdf_path, sha) == sha

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        ocr_mod.verify_pdf_sha256(pdf_path, "0" * 64)


def test_b4_b2_atomic_checkpoint_resume_skip_and_force(tmp_path: Path):
    """Atomic writes create valid checkpoints; reruns skip valid pages unless --force."""
    pdf_path, sha = _make_dummy_pdf(tmp_path)
    out_dir = tmp_path / "ocr_out"
    calls: list[int] = []

    def _tracking_ocr(p: int, idx0: int, dpi: int) -> Dict[str, Any]:
        calls.append(p)
        return _fake_ocr_fn(p, idx0, dpi)

    # First run: processes pages 1..3
    rep1 = ocr_mod.run_chunk_extraction(
        start_page=1,
        end_page=3,
        dpi=300,
        force=False,
        pdf_path=pdf_path,
        output_dir=out_dir,
        expected_sha256=sha,
        ocr_page_fn=_tracking_ocr,
    )
    assert rep1["counts"]["completed_this_run"] == 3
    assert rep1["counts"]["skipped_valid"] == 0
    assert calls == [1, 2, 3]
    # Ensure no leftover .tmp files exist
    tmp_files = list((out_dir / "pages").glob("*.tmp.*"))
    assert tmp_files == []

    # Second run without --force: skips all 3 valid checkpoints
    calls.clear()
    rep2 = ocr_mod.run_chunk_extraction(
        start_page=1,
        end_page=3,
        dpi=300,
        force=False,
        pdf_path=pdf_path,
        output_dir=out_dir,
        expected_sha256=sha,
        ocr_page_fn=_tracking_ocr,
    )
    assert rep2["counts"]["completed_this_run"] == 0
    assert rep2["counts"]["skipped_valid"] == 3
    assert calls == []

    # Third run with --force: reprocesses all 3 pages
    rep3 = ocr_mod.run_chunk_extraction(
        start_page=1,
        end_page=3,
        dpi=300,
        force=True,
        pdf_path=pdf_path,
        output_dir=out_dir,
        expected_sha256=sha,
        ocr_page_fn=_tracking_ocr,
    )
    assert rep3["counts"]["completed_this_run"] == 3
    assert calls == [1, 2, 3]


def test_b4_b2_invalid_checkpoint_detection_and_recovery(tmp_path: Path):
    """Corrupted, empty, or incomplete checkpoints are detected, quarantined, and recovered."""
    pdf_path, sha = _make_dummy_pdf(tmp_path)
    out_dir = tmp_path / "ocr_out"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    # Page 1: corrupted truncated JSON
    (pages_dir / "page_0001.json").write_text("{broken json", encoding="utf-8")
    # Page 2: incomplete status
    (pages_dir / "page_0002.json").write_text(
        json.dumps({"printed_page": 2, "status": "in_progress"}), encoding="utf-8"
    )

    is_v1, r1 = ocr_mod.validate_checkpoint(pages_dir / "page_0001.json", 1, 28, sha)
    assert not is_v1 and "corrupted_json" in r1
    is_v2, r2 = ocr_mod.validate_checkpoint(pages_dir / "page_0002.json", 2, 29, sha)
    assert not is_v2 and "missing_keys" in r2

    rep = ocr_mod.run_chunk_extraction(
        start_page=1,
        end_page=2,
        dpi=300,
        force=False,
        pdf_path=pdf_path,
        output_dir=out_dir,
        expected_sha256=sha,
        ocr_page_fn=_fake_ocr_fn,
    )
    assert rep["counts"]["completed_this_run"] == 2
    assert rep["counts"]["recovered_invalid"] == 2
    assert len(list(pages_dir.glob("*.invalid.*"))) == 2

    # Both checkpoints are now valid
    assert ocr_mod.validate_checkpoint(pages_dir / "page_0001.json", 1, 28, sha)[0]
    assert ocr_mod.validate_checkpoint(pages_dir / "page_0002.json", 2, 29, sha)[0]


def test_b4_b2_two_column_footnote_ordering_and_strict_attribution():
    """
    Two-column footnotes (modeled directly on printed p. 27) must be ordered
    left-column then right-column without interleaving, wrap '†' cleanly across
    columns, and strictly separate Anandagiri (A) from Sastri's editorial note (§).
    """
    # Intentionally interleaved top-to-bottom raw OCR lines as produced by RecognitionPredictor
    fn_lines = [
        {"text": "* Cp. 'Whatever exists not in the be-", "bbox": [93.0, 2146.0, 758.0, 2184.0], "confidence": 0.996},
        {"text": "fore the perception of the series of causes", "bbox": [815.0, 2147.0, 1496.0, 2184.0], "confidence": 1.0},
        {"text": "and effects must be illusory.—(A).", "bbox": [815.0, 2195.0, 1398.0, 2231.0], "confidence": 0.988},
        {"text": "ginning or in the end exists not really in", "bbox": [79.0, 2198.0, 758.0, 2232.0], "confidence": 0.999},
        {"text": "§ The objector evidently thinks that", "bbox": [832.0, 2243.0, 1496.0, 2281.0], "confidence": 0.997},
        {"text": "the present.' (Gaudapâdakàrikâs on the", "bbox": [78.0, 2243.0, 760.0, 2284.0], "confidence": 0.965},
        {"text": "there cannot be a thing which is neither", "bbox": [818.0, 2290.0, 1496.0, 2330.0], "confidence": 0.996},
        {"text": "Mándůkya-upanishad. IV, 31).—(A).", "bbox": [83.0, 2298.0, 694.0, 2331.0], "confidence": 0.960},
        {"text": "a cause nor an effect.", "bbox": [817.0, 2344.0, 1179.0, 2372.0], "confidence": 0.995},
        {"text": "† This implies that the Absolute Reality", "bbox": [95.0, 2347.0, 759.0, 2380.0], "confidence": 0.997},
        {"text": "is not conditioned by causality; and there-", "bbox": [79.0, 2395.0, 762.0, 2428.0], "confidence": 1.0},
    ]

    notes = parse_mod.reconstruct_footnotes(
        fn_lines=fn_lines,
        body_x0=74.0,
        body_x1=1500.0,
        printed_page=27,
        cfg=parse_mod.GeometryConfig(),
    )
    assert len(notes) == 3

    # Note 1: '*' in left column -> Anandagiri
    assert notes[0]["marker"] == "*"
    assert notes[0]["content_type"] == "sub_commentary_translation"
    assert notes[0]["layout_mode"] == "two_column"
    assert "beginning or in the end" in notes[0]["derived_text"]
    assert "Gaudapâdakàrikâs" in notes[0]["derived_text"]  # 1901 diacritics preserved
    assert "gaudapadakarikas" in notes[0]["normalized_search_text"]
    assert not notes[0]["needs_human_review"]

    # Note 2: '†' wraps from bottom of left column to top of right column -> Anandagiri
    assert notes[1]["marker"] == "†"
    assert notes[1]["columns_spanned"] == ["left", "right"]
    assert notes[1]["content_type"] == "sub_commentary_translation"
    assert "therefore the perception of the series of causes and effects must be illusory.—(A)." in notes[1]["derived_text"]
    assert not notes[1]["needs_human_review"]

    # Note 3: '§' in right column -> Sastri editorial note (NOT Anandagiri)
    assert notes[2]["marker"] == "§"
    assert notes[2]["content_type"] == "editorial_note"
    assert notes[2]["commentator"] == "Alladi Mahadeva Sastri"
    assert "neither a cause nor an effect." in notes[2]["derived_text"]
    assert not notes[2]["needs_human_review"]


def test_b4_b2_uncertain_attribution_flagged_needs_human_review():
    """Ambiguous (A) position, missing marker, or truncated note must be flagged needs_human_review."""
    ambiguous_lines = [
        {"text": "orphan continuation without leading marker", "bbox": [78.0, 2150.0, 1450.0, 2185.0], "confidence": 0.95},
        {"text": "* See note (A) above for another reading", "bbox": [78.0, 2200.0, 1450.0, 2235.0], "confidence": 0.95},
    ]
    notes = parse_mod.reconstruct_footnotes(
        fn_lines=ambiguous_lines,
        body_x0=74.0,
        body_x1=1500.0,
        printed_page=40,
        cfg=parse_mod.GeometryConfig(),
    )
    assert len(notes) == 2
    assert notes[0]["needs_human_review"] is True
    assert "footnote_without_leading_marker" in notes[0]["review_reasons"]
    # Mid-note "(A)" must NOT be auto-attributed to Anandagiri
    assert notes[1]["content_type"] == "editorial_note"
    assert notes[1]["needs_human_review"] is True
    assert "ambiguous_anandagiri_marker_position" in notes[1]["review_reasons"]


def test_b4_b2_verse_commentary_separation_and_raw_ocr_immutability(tmp_path: Path):
    """
    Verify Discourse XIII p. 278 separation (13.1 -> GITA_13_002, 13.2 -> GITA_13_003),
    Shankara Bhashyam attribution, --partial guard, and byte-level raw OCR preservation.
    """
    ocr_dir = tmp_path / "sastri_1901_ocr"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    p278_ckpt = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 278,
        "pdf_index_0based": 305,
        "pdf_page_1based": 306,
        "pdf_page_label": "278",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1950,
        "page_height_px": 2750,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 72.0,
        "status": "completed",
        "raw_text": "RAW UNTOUCHED TEXT WITH Kuntî AND renuncia-\ntion",
        "text_lines": [
            {"text": "[Dis. XIII.", "bbox": [1409.0, 166.0, 1685.0, 214.0], "confidence": 0.944},
            {"text": "THE BHAGAVAD-GÎTÂ.", "bbox": [710.0, 170.0, 1250.0, 214.0], "confidence": 0.98},
            {"text": "278", "bbox": [270.0, 170.0, 340.0, 214.0], "confidence": 0.99},
            {"text": "our body. In reference to this body, the Lord says:", "bbox": [272.0, 435.0, 1692.0, 483.0], "confidence": 0.999},
            {"text": "The Blessed Lord said:", "bbox": [671.0, 526.0, 1290.0, 568.0], "confidence": 0.998},
            {"text": "1. This, the body, O son of Kuntî, is called", "bbox": [389.0, 617.0, 1634.0, 668.0], "confidence": 0.991},
            {"text": "Kshetra; him who knows it, they who know of", "bbox": [328.0, 692.0, 1639.0, 742.0], "confidence": 0.999},
            {"text": "them call Kshetrajna.", "bbox": [330.0, 768.0, 889.0, 816.0], "confidence": 0.986},
            {"text": "In the words 'the body' the Lord specifies the thing", "bbox": [325.0, 852.0, 1689.0, 905.0], "confidence": 0.99},
            {"text": "referred to by the pronoun 'this.' Kshetra—the field, the", "bbox": [272.0, 921.0, 1689.0, 975.0], "confidence": 0.997},
            {"text": "Identity of the soul with the Lord.", "bbox": [508.0, 1733.0, 1471.0, 1780.0], "confidence": 0.999},
            {"text": "2. And do thou also know Me as Kshetrajna in", "bbox": [390.0, 2046.0, 1635.0, 2101.0], "confidence": 0.998},
            {"text": "all Kshetras, O Bharata.", "bbox": [331.0, 2124.0, 1120.0, 2172.0], "confidence": 0.988},
            {"text": "Do thou also know the Kshetrajna, described above, to", "bbox": [327.0, 2358.0, 1692.0, 2414.0], "confidence": 0.999},
            {"text": "be Myself, to be the Supreme Lord.", "bbox": [276.0, 2432.0, 1692.0, 2480.0], "confidence": 1.0},
            {"text": "3", "bbox": [1223.0, 2610.0, 1257.0, 2650.0], "confidence": 0.94},
        ],
        "warnings": [],
        "errors": [],
    }
    p278_path = pages_dir / "page_0278.json"
    p278_bytes_before = json.dumps(p278_ckpt, indent=2, ensure_ascii=False).encode("utf-8")
    p278_path.write_bytes(p278_bytes_before)

    # Full-book mode must fail when only 1/479 pages are present
    with pytest.raises(RuntimeError, match="requires all 479 printed pages"):
        parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=False)

    # --partial mode succeeds and marks outputs clearly as partial
    qa = parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    assert qa["coverage"]["mode"] == "partial"
    assert qa["coverage"]["is_complete_479_pages"] is False
    assert qa["coverage"]["warning"] is not None

    # Raw OCR file must be byte-for-byte unchanged
    assert p278_path.read_bytes() == p278_bytes_before

    verses_data = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))
    comm_data = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))

    assert verses_data["count"] == 2
    assert verses_data["verses"][0]["canonical_verse_id"] == "GITA_13_002"
    assert verses_data["verses"][0]["sastri_verse_number"] == 1
    assert "Kuntî" in verses_data["verses"][0]["raw_ocr_text"]
    assert "kunti" in verses_data["verses"][0]["normalized_search_text"]
    assert verses_data["verses"][1]["canonical_verse_id"] == "GITA_13_003"
    assert verses_data["verses"][1]["sastri_verse_number"] == 2

    # Shankara Bhashyam passages separated from verses and linked to GITA_13_002 / GITA_13_003
    bhashyam = comm_data["bhashyam_passages"]
    assert any(b["verse_id"] == "GITA_13_002" and "pronoun 'this.'" in b["derived_text"] for b in bhashyam)
    assert any(b["verse_id"] == "GITA_13_003" and "Supreme Lord" in b["derived_text"] for b in bhashyam)
    # Printer signature '3' and header '[Dis. XIII.' must be stripped
    assert qa["per_page_summary"][0]["footers_stripped"] == ["3"]
    assert "[Dis. XIII." in qa["per_page_summary"][0]["headers_stripped"]


def test_b4_b2_canonical_shankara_bhashyam_naming_and_schema_compat(tmp_path: Path):
    """
    Canonical content_type is 'shankara_bhashyam_translation' across corpus_schema.py
    and parse_sastri_1901.py; CHECK constraint remains strict against invalid values.
    """
    import sqlite3

    backend_dir = Path(__file__).resolve().parents[1]
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    from corpus_schema import CommentaryRecord, ensure_phase2a_schema

    db_path = tmp_path / "schema_compat.db"
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    ensure_phase2a_schema(conn)

    # Insert test manifest
    conn.execute(
        """
        INSERT INTO corpus_provenance_manifests (
            manifest_id, scripture, scope_target, verification_status, licensing_status,
            redistribution_cleared, input_file_sha256, recorded_by, recorded_at
        ) VALUES ('m_test', 'GITA', 'english_translation', 'pending_review', 'pending_clearance', 0, ?, 'test', '2026-12-03T00:00:00Z')
        """,
        ("a" * 64,),
    )

    rec = CommentaryRecord(
        id="COMM_GITA_13_002_SHANKARA_01",
        scripture="GITA",
        chapter_or_sarga=13,
        verse_id=None,
        granularity="verse",
        content_type="shankara_bhashyam_translation",
        original_author="Adi Shankaracharya",
        work_title="Bhagavad Gita Bhashyam",
        translator="Alladi Mahadeva Sastri",
        text="In the words 'the body' the Lord specifies Kshetra.",
        edition_reference="Mysore 1901 2nd ed., p. 278",
        page_start=278,
        page_end=278,
        sequence_order=1,
        manifest_id="m_test",
    )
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
            rec.id, rec.scripture, rec.chapter_or_sarga, rec.verse_id, rec.covered_verse_ids,
            rec.granularity, rec.content_type, rec.tradition_or_school, rec.original_author,
            rec.work_title, rec.translator, rec.language, rec.text, rec.text_norm, rec.edition_reference,
            rec.page_start, rec.page_end, rec.sequence_order, rec.manifest_id,
            rec.source_status, rec.translation_status, rec.data_status,
        ),
    )
    conn.commit()

    # CHECK constraint must still strictly reject arbitrary invalid content_type values
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO commentaries (
                id, scripture, chapter_or_sarga, granularity, content_type,
                original_author, work_title, text, edition_reference, sequence_order, manifest_id
            ) VALUES ('BAD_1', 'GITA', 13, 'verse', 'invalid_content_type', 'A', 'W', 'T', 'E', 2, 'm_test')
            """
        )
    conn.close()


def test_b4_b2_machine_classification_separated_from_human_verification(tmp_path: Path):
    """
    High OCR confidence (1.0) and auto-detected (A) markers must NEVER mark a passage
    as human-verified; every staged passage must carry separate fields and remain
    'pending_human_review'.
    """
    ocr_dir = tmp_path / "hv_sep"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    ckpt = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 27,
        "pdf_index_0based": 54,
        "pdf_page_1based": 55,
        "pdf_page_label": "27",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1600,
        "page_height_px": 2550,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "raw",
        "text_lines": [
            {"text": "[Dis. II.", "bbox": [75.0, 110.0, 260.0, 155.0], "confidence": 1.0},
            {"text": "16. Of the unreal no being there is.", "bbox": [194.0, 550.0, 1440.0, 604.0], "confidence": 1.0},
            {"text": "There is no bhava of the unreal asat.", "bbox": [74.0, 790.0, 1500.0, 840.0], "confidence": 1.0},
            {"text": "* Whatever exists not in the beginning.—(A).", "bbox": [93.0, 2146.0, 1490.0, 2180.0], "confidence": 1.0},
        ],
        "warnings": [],
        "errors": [],
    }
    (pages_dir / "page_0027.json").write_text(json.dumps(ckpt), encoding="utf-8")

    parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    verses = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"]
    comms = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))

    assert comms["production_promotion_scope"] == ["shankara_bhashyam_translation"]
    all_passages = (
        verses
        + comms["bhashyam_passages"]
        + comms["anandagiri_notes_staging_only"]
        + comms["sastri_editorial_notes_staging_only"]
    )
    assert len(all_passages) == 3

    for item in all_passages:
        assert item["ocr_confidence"]["min"] == 1.0
        assert "content_type" in item["machine_classification"]
        assert "basis" in item["attribution_evidence"]
        assert item["human_verification_status"] == "pending_human_review"
        assert item["verified_by"] is None
        assert item["verified_at"] is None


def test_b4_b2_p278_verse_13_2_incomplete_fragment_not_treated_as_complete(tmp_path: Path):
    """
    Regression test for p. 278 verse 13.2 ending with 'the knowledge' (no terminal
    punctuation): must NOT be treated as complete; must be flagged incomplete/pending.
    """
    ocr_dir = tmp_path / "p278_reg"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    ckpt = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 278,
        "pdf_index_0based": 305,
        "pdf_page_1based": 306,
        "pdf_page_label": "278",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1950,
        "page_height_px": 2750,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 72.0,
        "status": "completed",
        "raw_text": "raw",
        "text_lines": [
            {"text": "[Dis. XIII.", "bbox": [1409.0, 166.0, 1685.0, 214.0], "confidence": 0.99},
            {"text": "2. And do thou also know Me as Kshetrajna in", "bbox": [390.0, 2046.0, 1635.0, 2101.0], "confidence": 0.998},
            {"text": "all Kshetras, O Bharata. The knowledge of", "bbox": [331.0, 2124.0, 1642.0, 2172.0], "confidence": 0.988},
            {"text": "Kshetra and Kshetrajna is deemed by Me as the", "bbox": [331.0, 2197.0, 1634.0, 2248.0], "confidence": 0.999},
            {"text": "knowledge", "bbox": [334.0, 2275.0, 618.0, 2321.0], "confidence": 0.988},
            {"text": "Do thou also know the Kshetrajna, described above, to", "bbox": [327.0, 2358.0, 1692.0, 2414.0], "confidence": 0.999},
            {"text": "be Myself, to be the Supreme Lord, not a being of the", "bbox": [276.0, 2432.0, 1692.0, 2480.0], "confidence": 1.0},
        ],
        "warnings": [],
        "errors": [],
    }
    (pages_dir / "page_0278.json").write_text(json.dumps(ckpt), encoding="utf-8")

    parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    verses = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"]
    bhashyam = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))["bhashyam_passages"]

    assert len(verses) == 1
    v13_2 = verses[0]
    assert v13_2["canonical_verse_id"] == "GITA_13_003"
    assert v13_2["is_complete"] is False
    assert v13_2["continuation_status"] == "incomplete_missing_terminal_punctuation"
    assert v13_2["needs_human_review"] is True
    assert v13_2["human_verification_status"] == "pending_human_review"
    assert len(v13_2["page_segments"]) == 1 and v13_2["page_segments"][0]["printed_page"] == 278

    # Trailing Bhashyam ending with 'not a being of the' must also be flagged incomplete_pending_next_page
    assert len(bhashyam) == 1
    assert bhashyam[0]["content_type"] == "shankara_bhashyam_translation"
    assert bhashyam[0]["is_complete"] is False
    assert bhashyam[0]["continuation_status"] == "incomplete_pending_next_page"
    assert bhashyam[0]["needs_human_review"] is True


def test_b4_b2_cross_page_verse_bhashyam_and_footnote_continuation(tmp_path: Path):
    """
    Contiguous cross-page continuations (verse, Shankara Bhashyam, and footnote)
    preserve segment-level page provenance and reconstruct cleanly when page p+1 is
    present, while remaining incomplete/pending when page p+1 is absent.
    """
    ocr_dir = tmp_path / "cross_page"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    # Page 10: Bhashyam prose, then verse 5 split at bottom of page, plus incomplete footnote
    p10 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 10,
        "pdf_index_0based": 37,
        "pdf_page_1based": 38,
        "pdf_page_label": "10",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1600,
        "page_height_px": 2550,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p10",
        "text_lines": [
            {"text": "[Dis. I.", "bbox": [1300.0, 110.0, 1490.0, 150.0], "confidence": 0.99},
            {"text": "Introductory remark before verse five.", "bbox": [74.0, 300.0, 1500.0, 350.0], "confidence": 0.99},
            {"text": "5. Dhrishtaketu, Chekitana, and the valiant", "bbox": [194.0, 1800.0, 1440.0, 1850.0], "confidence": 0.99},
            {"text": "* This note begins on page ten and con-", "bbox": [90.0, 2150.0, 1480.0, 2182.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }

    # Page 11: Verse 5 continuation at top, then Bhashyam continuing onto page 12, plus footnote continuation ending in (A).
    p11 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 11,
        "pdf_index_0based": 38,
        "pdf_page_1based": 39,
        "pdf_page_label": "11",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1600,
        "page_height_px": 2550,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p11",
        "text_lines": [
            {"text": "11", "bbox": [1430.0, 110.0, 1490.0, 150.0], "confidence": 0.99},
            {"text": "king of Kasi, Purujit and Kuntibhoja.", "bbox": [134.0, 300.0, 1430.0, 350.0], "confidence": 0.99},
            {"text": "Here the commentary begins on page eleven and con-", "bbox": [74.0, 450.0, 1500.0, 500.0], "confidence": 0.99},
            {"text": "tinues on page eleven with the", "bbox": [74.0, 520.0, 1500.0, 570.0], "confidence": 0.99},
            {"text": "tinues cleanly onto page eleven.—(A).", "bbox": [90.0, 2150.0, 1480.0, 2182.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }

    # Page 12: Bhashyam continuation completes the sentence from page 11
    p12 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 12,
        "pdf_index_0based": 39,
        "pdf_page_1based": 40,
        "pdf_page_label": "12",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1600,
        "page_height_px": 2550,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p12",
        "text_lines": [
            {"text": "[Dis. I.", "bbox": [1300.0, 110.0, 1490.0, 150.0], "confidence": 0.99},
            {"text": "enumeration of the Pandava warriors.", "bbox": [74.0, 300.0, 1500.0, 350.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }

    # Step 1: Parse with ONLY page 10 present -> verse & footnote must be incomplete_pending_next_page
    (pages_dir / "page_0010.json").write_text(json.dumps(p10), encoding="utf-8")
    parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    v_only10 = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"][0]
    fn_only10 = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))["sastri_editorial_notes_staging_only"][0]
    assert v_only10["is_complete"] is False
    assert v_only10["continuation_status"] == "incomplete_pending_next_page"
    assert fn_only10["is_complete"] is False
    assert fn_only10["continuation_status"] == "incomplete_pending_next_page"

    # Step 2: Add pages 11 and 12 -> all three reconstruct cleanly with segment provenance
    (pages_dir / "page_0011.json").write_text(json.dumps(p11), encoding="utf-8")
    (pages_dir / "page_0012.json").write_text(json.dumps(p12), encoding="utf-8")
    parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)

    verses = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"]
    comms = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))

    # Reconstructed cross-page verse (p. 10 -> p. 11)
    assert len(verses) == 1
    assert verses[0]["canonical_verse_id"] == "GITA_01_005"
    assert verses[0]["page_start"] == 10 and verses[0]["page_end"] == 11
    assert [s["printed_page"] for s in verses[0]["page_segments"]] == [10, 11]
    assert verses[0]["is_complete"] is True
    assert verses[0]["continuation_status"] == "reconstructed_cross_page"
    assert "valiant king of Kasi, Purujit and Kuntibhoja." in verses[0]["derived_text"]
    assert verses[0]["human_verification_status"] == "pending_human_review"

    # Reconstructed cross-page Shankara Bhashyam (p. 11 -> p. 12)
    bhashyam_v5 = [b for b in comms["bhashyam_passages"] if b["verse_id"] == "GITA_01_005"]
    assert len(bhashyam_v5) == 1
    assert bhashyam_v5[0]["content_type"] == "shankara_bhashyam_translation"
    assert bhashyam_v5[0]["page_start"] == 11 and bhashyam_v5[0]["page_end"] == 12
    assert [s["printed_page"] for s in bhashyam_v5[0]["page_segments"]] == [11, 12]
    assert bhashyam_v5[0]["is_complete"] is True
    assert bhashyam_v5[0]["continuation_status"] == "reconstructed_cross_page"
    assert "continues on page eleven with the enumeration of the Pandava warriors." in bhashyam_v5[0]["derived_text"]

    # Reconstructed cross-page footnote (p. 10 -> p. 11) now cleanly attributed to Anandagiri via (A).
    anandagiri = comms["anandagiri_notes_staging_only"]
    assert len(anandagiri) == 1
    assert anandagiri[0]["page_start"] == 10 and anandagiri[0]["page_end"] == 11
    assert [s["printed_page"] for s in anandagiri[0]["page_segments"]] == [10, 11]
    assert anandagiri[0]["is_complete"] is True
    assert anandagiri[0]["continuation_status"] == "reconstructed_cross_page"
    assert "continues cleanly onto page eleven.—(A)." in anandagiri[0]["derived_text"]
    assert anandagiri[0]["human_verification_status"] == "pending_human_review"


# ---------------------------------------------------------------------------
# Chunk 1 Parser Tuning Regression Tests (Defects 1-5)
# ---------------------------------------------------------------------------


def test_b4_b2_same_row_bbox_merging_p8_p22_p30_and_column_negative():
    """
    Defect 1: Merge same-row split verse numbers (p. 8 '13.', p. 22 'ĮI,', p. 30 '17.')
    left-to-right while preserving every original bbox & confidence, and NEVER merge
    unrelated same-height two-column blocks or footnote markers.
    """
    cfg = parse_mod.GeometryConfig()
    body_width = 1420.0

    # Positive cases: p. 8 (13.), p. 22 (ĮI,), p. 30 (17.)
    split_cases = [
        [
            {"text": "Then, all at once, conches and kettledrums,", "bbox": [455.0, 2165.0, 1577.0, 2219.0], "confidence": 0.99},
            {"text": "13.", "bbox": [344.0, 2178.0, 431.0, 2215.0], "confidence": 0.96},
        ],
        [
            {"text": "For those who deserve no grief thou hast grieved,", "bbox": [374.0, 2407.0, 1601.0, 2458.0], "confidence": 0.99},
            {"text": "ĮI,", "bbox": [246.0, 2417.0, 334.0, 2457.0], "confidence": 0.72},
        ],
        [
            {"text": "But know that to be imperishable by which all", "bbox": [425.0, 1687.0, 1606.0, 1738.0], "confidence": 0.99},
            {"text": "17.", "bbox": [312.0, 1700.0, 400.0, 1740.0], "confidence": 0.98},
        ],
    ]
    expected_prefixes = ["13. Then, all at once", "ĮI, For those who deserve", "17. But know that to be"]
    for lines, prefix in zip(split_cases, expected_prefixes):
        merged = parse_mod.merge_same_row_lines(lines, body_width, cfg)
        assert len(merged) == 1
        assert merged[0]["was_merged_row"] is True
        assert merged[0]["text"].startswith(prefix)
        assert len(merged[0]["source_lines"]) == 2
        assert merged[0]["source_lines"][0]["bbox"] == lines[1]["bbox"]
        assert merged[0]["source_lines"][1]["bbox"] == lines[0]["bbox"]

    # Negative case 1: Two unrelated same-height columns must NOT merge
    two_col = [
        {"text": "by different commentators. Anandagiri's", "bbox": [231.0, 2341.0, 909.0, 2380.0], "confidence": 0.99},
        {"text": "abler leader than the enemy's, is more", "bbox": [965.0, 2341.0, 1639.0, 2375.0], "confidence": 0.99},
    ]
    res_col = parse_mod.merge_same_row_lines(two_col, body_width, cfg)
    assert len(res_col) == 2

    # Negative case 2: Footnote marker line must NOT merge into body prose
    fn_overlap = [
        {"text": "* Short note", "bbox": [240.0, 2150.0, 420.0, 2185.0], "confidence": 0.99},
        {"text": "ordinary body text on same y", "bbox": [450.0, 2148.0, 1500.0, 2188.0], "confidence": 0.99},
    ]
    res_fn = parse_mod.merge_same_row_lines(fn_overlap, body_width, cfg)
    assert len(res_fn) == 2


def test_b4_b2_verse_only_page_and_all_seven_known_verse_ranges(tmp_path: Path):
    """
    Defect 2: Detect numbered verses on verse-only pages without Bhashyam prose,
    preserve all 7 known Discourse I verse ranges with content_type='sastri_verse_range'
    and covered_verse_ids, and never misclassify them as Shankara Bhashyam.
    """
    ocr_dir = tmp_path / "verse_only"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    p9 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 9,
        "pdf_index_0based": 36,
        "pdf_page_1based": 37,
        "pdf_page_label": "9",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "raw",
        "text_lines": [
            {"text": "Dis. I.", "bbox": [1437.0, 110.0, 1634.0, 155.0], "confidence": 0.99},
            {"text": "19. That tumultuous sound rent the hearts of the sons.", "bbox": [140.0, 300.0, 1390.0, 352.0], "confidence": 0.99},
            {"text": "20-22. Then seeing the people of Dhritarashtra arrayed.", "bbox": [140.0, 420.0, 1390.0, 472.0], "confidence": 0.99},
            {"text": "23. I will observe those who are assembled here.", "bbox": [140.0, 540.0, 1390.0, 592.0], "confidence": 0.99},
            {"text": "24-25. O descendant of Bharata, Hrishikesa drove the car.", "bbox": [140.0, 660.0, 1390.0, 712.0], "confidence": 0.99},
            {"text": "25-27. Then the son of Pritha saw arrayed both armies.", "bbox": [140.0, 780.0, 1390.0, 832.0], "confidence": 0.99},
            {"text": "27-28. When the son of Kunti saw all the kinsmen.", "bbox": [140.0, 900.0, 1390.0, 952.0], "confidence": 0.99},
            {"text": "28-29. Seeing these kinsmen, my limbs droop down.", "bbox": [140.0, 1020.0, 1390.0, 1072.0], "confidence": 0.99},
            {"text": "33-34. They for whose sake dominion is desired.", "bbox": [140.0, 1140.0, 1390.0, 1192.0], "confidence": 0.99},
            {"text": "38-39. Though these whose intelligence is overpowered.", "bbox": [140.0, 1260.0, 1390.0, 1312.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }
    (pages_dir / "page_0009.json").write_text(json.dumps(p9), encoding="utf-8")

    parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    verses = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"]
    bhashyam = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))["bhashyam_passages"]

    # Zero verses misclassified as Shankara Bhashyam
    assert bhashyam == []
    assert len(verses) == 9

    ranges = [v for v in verses if v["content_type"] == "sastri_verse_range"]
    assert len(ranges) == 7
    expected_ranges = {
        "1.20-22": ["GITA_01_020", "GITA_01_021", "GITA_01_022"],
        "1.24-25": ["GITA_01_024", "GITA_01_025"],
        "1.25-27": ["GITA_01_025", "GITA_01_026", "GITA_01_027"],
        "1.27-28": ["GITA_01_027", "GITA_01_028"],
        "1.28-29": ["GITA_01_028", "GITA_01_029"],
        "1.33-34": ["GITA_01_033", "GITA_01_034"],
        "1.38-39": ["GITA_01_038", "GITA_01_039"],
    }
    for r in ranges:
        assert r["covered_verse_ids"] == expected_ranges[r["source_verse_range"]]
        assert r["human_verification_status"] == "pending_human_review"


def test_b4_b2_ocr_verse_number_variant_requires_corroboration():
    """
    Defect 2 safeguard: OCR verse-number variants ('ĮI,', 'I4.') are accepted ONLY
    with sequence or split-row + speaker corroboration, and rejected for arbitrary prose.
    """
    cfg = parse_mod.GeometryConfig()
    ln_variant = {
        "text": "ĮI, For those who deserve no grief.",
        "bbox": [246.0, 2407.0, 1601.0, 2458.0],
        "was_merged_row": True,
    }
    # Accepted with sequence corroboration (last=10 -> 11)
    m_ok = parse_mod._match_verse_start(
        ln=ln_variant, left_indent=55.0, right_indent=20.0, body_width=1420.0,
        is_verse_only_page=False, last_sastri_verse_num=10,
        preceded_by_speaker_or_intro=True, cfg=cfg,
    )
    assert m_ok is not None and m_ok[0] == 11 and m_ok[3] is True

    # Rejected when arbitrary unmerged body text has no corroboration
    ln_arbitrary = {
        "text": "II. Arbitrary Roman section in body prose.",
        "bbox": [246.0, 800.0, 1500.0, 850.0],
        "was_merged_row": False,
    }
    m_reject = parse_mod._match_verse_start(
        ln=ln_arbitrary, left_indent=55.0, right_indent=120.0, body_width=1420.0,
        is_verse_only_page=False, last_sastri_verse_num=40,
        preceded_by_speaker_or_intro=False, cfg=cfg,
    )
    assert m_reject is None


def test_b4_b2_tall_two_column_and_star_footnotes_plus_negative_body_guard():
    """
    Defect 3: Detect tall two-column footnotes starting around y=0.56 (p. 3 / p. 28)
    and ★-marked footnotes (p. 7-8), while NOT classifying ordinary body text containing
    marker-like characters or narrow lines as footnotes.
    """
    cfg = parse_mod.GeometryConfig()
    body_x0, body_x1, body_h = 240.0, 1660.0, 50.0
    page_h = 2713

    # Tall two-column footnote starting at y=1531 (y%=0.564) + ordinary body line with '*'
    lines = [
        {"text": "* Ordinary full-height body line with leading star.", "bbox": [240.0, 1200.0, 1655.0, 1252.0], "confidence": 0.99},
        {"text": "Short narrow body end.", "bbox": [240.0, 1300.0, 720.0, 1350.0], "confidence": 0.99},
        {"text": "He appears to the world as though He is born.", "bbox": [240.0, 1420.0, 1655.0, 1470.0], "confidence": 0.99},
        {"text": "★ This sloka is differently interpreted", "bbox": [245.0, 1531.0, 920.0, 1567.0], "confidence": 0.99},
        {"text": "not two distinct realities, related to each", "bbox": [980.0, 1533.0, 1655.0, 1565.0], "confidence": 0.99},
        {"text": "by different commentators.—(A).", "bbox": [245.0, 1580.0, 915.0, 1615.0], "confidence": 0.99},
        {"text": "other as universal and particulars.", "bbox": [980.0, 1580.0, 1650.0, 1612.0], "confidence": 0.99},
    ]
    body_lines, fn_lines = parse_mod._separate_footnote_lines(
        lines, page_h, body_x0, body_x1, body_h, cfg
    )
    # Ordinary body lines (including the full-height '*' line and narrow body end) stay in body
    assert len(body_lines) == 3
    assert len(fn_lines) == 4

    notes = parse_mod.reconstruct_footnotes(fn_lines, body_x0, body_x1, printed_page=8, cfg=cfg)
    assert len(notes) == 1
    assert notes[0]["marker"] == "★"
    assert notes[0]["layout_mode"] == "two_column"


def test_b4_b2_content_aware_header_stripping_and_audit_preservation():
    """
    Defect 4: Strip actual running headers (with auditable exclusion records) while
    retaining first-line body prose near the top margin (p. 58, 67, 77, 83, 93 pattern).
    """
    cfg = parse_mod.GeometryConfig()
    lines = [
        {"text": "Dis. II.", "bbox": [1445.0, 55.0, 1646.0, 104.0], "confidence": 0.98},
        {"text": "THE BHAGAVAD-GÎTÂ.", "bbox": [654.0, 62.0, 1164.0, 102.0], "confidence": 0.99},
        {"text": "58", "bbox": [227.0, 62.0, 292.0, 115.0], "confidence": 0.99},
        {"text": "karana) is turned towards the objects of the senses—i.e.,", "bbox": [224.0, 176.0, 1640.0, 230.0], "confidence": 0.99},
    ]
    excluded, remaining, disc = parse_mod._detect_header_lines(
        lines, page_width=1730, page_height=2713, printed_page=58, cfg=cfg
    )
    assert disc == 2
    assert len(excluded) == 3
    assert all(
        {"printed_page", "original_text", "bbox", "exclusion_reason"} <= set(rec.keys())
        for rec in excluded
    )
    # First body-prose line at y=176 (y%=0.065) MUST be preserved
    assert len(remaining) == 1
    assert remaining[0]["text"].startswith("karana) is turned towards")


def test_b4_b2_punctuation_completeness_colon_blocks_and_surya_markup_cleaning(tmp_path: Path):
    """
    Defect 5:
    - Blocks ending in '.', '?', '!', ':', ':—' with optional quotes/footnote markers are punctuation_complete.
    - Colon-ending introductory blocks stay distinct from structural completeness ('introductory_colon_block').
    - Stray <i>, </i>, <b>, </b>, <math>, </math> tags are removed ONLY from derived fields,
      preserving raw_ocr_text and non-target angle brackets byte-for-byte.
    """
    # Punctuation tests with quotes and footnote markers
    for sample in [
        'This is the teaching." *',
        "He incurs sin.' †",
        "The Self is real.★",
        "Why then dost thou grieve?§",
    ]:
        p_status, is_colon = parse_mod.classify_punctuation(sample)
        assert p_status == "punctuation_complete"
        assert is_colon is False

    # Colon-ending introductory block
    p_colon, is_colon = parse_mod.classify_punctuation("In reference to this body, the Lord says:—")
    assert p_colon == "punctuation_complete"
    assert is_colon is True

    # Targeted Surya markup cleaning only (preserves non-target <keep>)
    raw = "Dh<i>r</i>itarâsh<i>t</i>ra saw <math>Prithâ</math> and <b>Arjuna</b> <keep>ok</keep>."
    cleaned = parse_mod.clean_surya_markup(raw)
    assert cleaned == "Dhritarâshtra saw Prithâ and Arjuna <keep>ok</keep>."

    # End-to-end check on a page with colon-ending Bhashyam + Surya tags + byte-for-byte raw preservation
    ocr_dir = tmp_path / "defect5"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)
    ckpt = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 22,
        "pdf_index_0based": 49,
        "pdf_page_1based": 50,
        "pdf_page_label": "22",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": raw,
        "text_lines": [
            {"text": "Dis. II.", "bbox": [1404.0, 109.0, 1624.0, 157.0], "confidence": 0.99},
            {"text": "Lord <i>Vâsudeva</i> spoke to <math>Arjuna</math> in the following words:—", "bbox": [185.0, 500.0, 1601.0, 550.0], "confidence": 0.99},
            {"text": "12. Never did I not exist, nor thou.\" *", "bbox": [310.0, 620.0, 1520.0, 670.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }
    p22_path = pages_dir / "page_0022.json"
    raw_bytes_before = json.dumps(ckpt, indent=2, ensure_ascii=False).encode("utf-8")
    p22_path.write_bytes(raw_bytes_before)

    parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    assert p22_path.read_bytes() == raw_bytes_before

    comms = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))
    verses = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"]

    b = comms["bhashyam_passages"][0]
    assert b["punctuation_status"] == "punctuation_complete"
    assert b["completeness_status"] == "introductory_colon_block"
    assert b["is_complete"] is False  # Structural completeness kept distinct from colon punctuation
    assert "<i>" in b["raw_ocr_text"] and "<math>" in b["raw_ocr_text"]
    assert "<i>" not in b["derived_text"] and "<math>" not in b["derived_text"]
    assert "<i>" not in b["normalized_search_text"] and "<math>" not in b["normalized_search_text"]

    assert verses[0]["punctuation_status"] == "punctuation_complete"
    assert verses[0]["completeness_status"] == "complete"
    assert verses[0]["is_complete"] is True


# ---------------------------------------------------------------------------
# Actual Extraction QA Corrections Regression Tests (Items 1-9)
# ---------------------------------------------------------------------------


def test_b4_qa_overlapping_verse_range_validation_without_deletion(tmp_path: Path):
    """
    QA Item 1: Overlapping Sastri verse ranges on p. 10 (1.24-25, 1.25-27, 1.27-28, 1.28-29)
    must detect duplicate canonical coverage (GITA_01_025, GITA_01_027, GITA_01_028),
    record conflicting source ranges, flag every participating record for human review,
    and NEVER silently delete or rewrite any range.
    """
    ocr_dir = tmp_path / "qa_overlap"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    p10 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 10,
        "pdf_index_0based": 37,
        "pdf_page_1based": 38,
        "pdf_page_label": "10",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p10",
        "text_lines": [
            {"text": "Dis. I.", "bbox": [1454.0, 119.0, 1640.0, 171.0], "confidence": 0.99},
            {"text": "24-25. O descendant of Bharata, Hrishikesa stationed the car.", "bbox": [348.0, 864.0, 1594.0, 916.0], "confidence": 0.99},
            {"text": "25-27. Then the son of <math>Prith\\hat{a}</math> saw arrayed fathers.", "bbox": [347.0, 1347.0, 1593.0, 1399.0], "confidence": 0.99},
            {"text": "27-28. When the son of Kunti saw all the kinsmen standing:", "bbox": [346.0, 1679.0, 1595.0, 1730.0], "confidence": 0.99},
            {"text": "28-29. Seeing these kinsmen, my limbs droop down.", "bbox": [351.0, 2172.0, 1591.0, 2227.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }
    (pages_dir / "page_0010.json").write_text(json.dumps(p10), encoding="utf-8")

    qa = parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    verses_data = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))
    verses = verses_data["verses"]

    # None of the 4 ranges may be deleted or rewritten
    assert len(verses) == 4
    assert [v["source_verse_range"] for v in verses] == ["1.24-25", "1.25-27", "1.27-28", "1.28-29"]

    conflicts = qa["duplicate_verse_coverage_conflicts"]
    assert [c["canonical_verse_id"] for c in conflicts] == [
        "GITA_01_025",
        "GITA_01_027",
        "GITA_01_028",
    ]
    for v in verses:
        assert v["has_overlapping_canonical_coverage"] is True
        assert "overlapping_canonical_verse_coverage" in v["review_reasons"]
        assert v["needs_human_review"] is True
        assert v["human_verification_status"] == "pending_human_review"


def test_b4_qa_truncated_verses_gutter_specks_cross_page_1_20_22_and_disc3_3_3_9(tmp_path: Path):
    """
    QA Item 2:
    - Recover p. 63 verses (2.61-2.62) despite interleaved left-gutter bleed specks and right-margin 'Ca.' speck.
    - Reconstruct cross-page 1.20-22 (p. 9 -> p. 10) despite footer signature '2' at y%=0.916,
      with zero Discourse I leakage into bhashyam_passages.
    - Detect Discourse III 3.3 ('· 3.') and 3.9 ('g.') and isolate post-verse sub-headings (2.3 / 2.10).
    """
    ocr_dir = tmp_path / "qa_trunc"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    # Pages 9-10: cross-page 1.20-22 with footer signature '2' at y=2486
    p9 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 9,
        "pdf_index_0based": 36,
        "pdf_page_1based": 37,
        "pdf_page_label": "9",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p9",
        "text_lines": [
            {"text": "FIRST DISCOURSE.", "bbox": [446.0, 200.0, 1081.0, 248.0], "confidence": 0.99},
            {"text": "19. That tumultuous sound rent the hearts.", "bbox": [139.0, 1606.0, 1396.0, 1656.0], "confidence": 0.99},
            {"text": "20-22. Then seeing the people arrayed, Arjuna said: that I may just see those", "bbox": [138.0, 2318.0, 1398.0, 2376.0], "confidence": 0.99},
            {"text": "2", "bbox": [1260.0, 2486.0, 1290.0, 2516.0], "confidence": 0.95},
        ],
        "warnings": [],
        "errors": [],
    }
    p10 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 10,
        "pdf_index_0based": 37,
        "pdf_page_1based": 38,
        "pdf_page_label": "10",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p10",
        "text_lines": [
            {"text": "Dis. I.", "bbox": [1454.0, 119.0, 1640.0, 171.0], "confidence": 0.99},
            {"text": "who stand here desirous to fight in this strife of battle.", "bbox": [292.0, 280.0, 1590.0, 330.0], "confidence": 0.99},
            {"text": "23. I will observe those who are assembled here.", "bbox": [350.0, 426.0, 1590.0, 477.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }

    # Page 63: left-gutter bleed specks + right-gutter 'Ca.' speck + post-verse centered sub-heading
    p63 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 63,
        "pdf_index_0based": 90,
        "pdf_page_1based": 91,
        "pdf_page_label": "63",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p63",
        "text_lines": [
            {"text": "Dis. II.", "bbox": [1445.0, 99.0, 1650.0, 145.0], "confidence": 0.99},
            {"text": "The senses are dangerous. They agitate the mind of the man.", "bbox": [89.0, 287.0, 1507.0, 335.0], "confidence": 0.99},
            {"text": "61. Restraining them all, a man should remain", "bbox": [201.0, 767.0, 1448.0, 818.0], "confidence": 0.99},
            {"text": "13", "bbox": [0.0, 807.0, 18.0, 838.0], "confidence": 0.49},
            {"text": "steadfast, intent on Me. His knowledge is steady", "bbox": [145.0, 843.0, 1448.0, 895.0], "confidence": 0.99},
            {"text": "n", "bbox": [0.0, 879.0, 18.0, 909.0], "confidence": 0.44},
            {"text": "whose senses are under control.", "bbox": [149.0, 920.0, 973.0, 962.0], "confidence": 0.99},
            {"text": "Ca.", "bbox": [1701.0, 925.0, 1728.0, 965.0], "confidence": 0.71},
            {"text": "Thought of sense-objects is the source of evil.", "bbox": [230.0, 1020.0, 1360.0, 1068.0], "confidence": 0.99},
            {"text": "He should bring the senses under control and sit calm in the Self.", "bbox": [87.0, 1120.0, 1507.0, 1170.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }

    # Page 86: '· 3.' and '8.' -> 'g.' sequence in Discourse III
    p86 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 86,
        "pdf_index_0based": 113,
        "pdf_page_1based": 114,
        "pdf_page_label": "86",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p86",
        "text_lines": [
            {"text": "Dis. III.", "bbox": [1451.0, 117.0, 1676.0, 165.0], "confidence": 0.99},
            {"text": "The Blessed Lord gives the reply to the question in full detail.", "bbox": [260.0, 310.0, 1679.0, 360.0], "confidence": 0.99},
            {"text": "· 3. In this world a twofold path was taught by Me.", "bbox": [343.0, 556.0, 1618.0, 607.0], "confidence": 0.99},
            {"text": "8. Do thou perform thy bounden duty; action is superior.", "bbox": [376.0, 800.0, 1618.0, 851.0], "confidence": 0.99},
            {"text": "g. Except in the case of action for Sacrifice's sake, this world is bound.", "bbox": [371.0, 1464.0, 1617.0, 1514.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }

    for fn, payload in [
        ("page_0009.json", p9),
        ("page_0010.json", p10),
        ("page_0063.json", p63),
        ("page_0086.json", p86),
    ]:
        (pages_dir / fn).write_text(json.dumps(payload), encoding="utf-8")

    qa = parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    verses = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"]
    comms = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))

    # Zero Discourse I Bhashyam
    assert [b for b in comms["bhashyam_passages"] if b["discourse"] == 1] == []

    # 1.20-22 reconstructed across p. 9 -> p. 10
    v20 = next(v for v in verses if v["source_verse_range"] == "1.20-22")
    assert v20["page_start"] == 9 and v20["page_end"] == 10
    assert v20["is_complete"] is True
    assert "who stand here desirous to fight" in v20["derived_text"]

    # 2.61 recovered completely without gutter specks ('13', 'n', 'Ca.') or sub-heading leak
    v61 = next(v for v in verses if v["canonical_verse_id"] == "GITA_02_061")
    assert v61["is_complete"] is True
    assert v61["derived_text"].endswith("whose senses are under control.")
    assert "Ca." not in v61["derived_text"]
    assert "Thought of sense-objects" not in v61["derived_text"]
    assert qa["counts"]["margin_specks_excluded_count"] == 3

    # 3.3 and 3.9 both detected cleanly
    cids_d3 = [v["canonical_verse_id"] for v in verses if v["discourse"] == 3]
    assert "GITA_03_003" in cids_d3
    assert "GITA_03_009" in cids_d3
    v3_9 = next(v for v in verses if v["canonical_verse_id"] == "GITA_03_009")
    assert v3_9["needs_human_review"] is True
    assert "ocr_verse_number_variant_inferred" in v3_9["review_reasons"]


def test_b4_qa_surya_latex_math_safe_normalization_and_unsupported_flagging(tmp_path: Path):
    """
    QA Item 3: Normalize safe diacritic macros (Prith\\hat{a} -> Prithâ, pram\\hat{a}tri -> pramâtri)
    in derived fields ONLY while preserving raw_ocr_text byte-for-byte, and preserve + flag
    unsupported expressions (\\(\\xi\\), \\sum_and) for human review.
    """
    raw_ok = "25-27. Then the son of <math>Prith\\hat{a}</math> saw (pram<math>\\hat{a}tri</math>) and pandit\\(\\hat{a}h\\)."
    norm_ok, unres_ok = parse_mod.normalize_surya_math_markup(raw_ok)
    assert norm_ok == "25-27. Then the son of Prithâ saw (pramâtri) and panditâh."
    assert unres_ok == []

    raw_bad = "For \\(\\xi\\), not as 'a blue lotus' \\sum_and specifically \\ - Wrath."
    norm_bad, unres_bad = parse_mod.normalize_surya_math_markup(raw_bad)
    assert "\\xi" in norm_bad and "\\sum_" in norm_bad
    assert len(unres_bad) >= 2

    ocr_dir = tmp_path / "qa_math"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)
    ckpt = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 23,
        "pdf_index_0based": 50,
        "pdf_page_1based": 51,
        "pdf_page_label": "23",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": raw_bad,
        "text_lines": [
            {"text": "Dis. II.", "bbox": [1400.0, 100.0, 1620.0, 150.0], "confidence": 0.99},
            {"text": "32. Happy Kshatriyas, O son of <math>Prith\\hat{a}</math>, find heaven.", "bbox": [180.0, 500.0, 1400.0, 550.0], "confidence": 0.99},
            {"text": "For \\(\\xi\\), the wise (pandit\\(\\hat{a}h\\)) grieve not.", "bbox": [100.0, 700.0, 1530.0, 750.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }
    (pages_dir / "page_0023.json").write_text(json.dumps(ckpt), encoding="utf-8")

    qa = parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    verse = json.loads((ocr_dir / "verses_1901.json").read_text(encoding="utf-8"))["verses"][0]
    bhashyam = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))["bhashyam_passages"][0]

    assert "<math>Prith\\hat{a}</math>" in verse["raw_ocr_text"]
    assert "Prithâ" in verse["derived_text"] and "\\hat" not in verse["derived_text"]
    assert verse["unresolved_math_expressions"] == []

    assert "\\(\\xi\\)" in bhashyam["raw_ocr_text"]
    assert "\\xi" in bhashyam["derived_text"]
    assert "panditâh" in bhashyam["derived_text"]
    assert bhashyam["needs_human_review"] is True
    assert "unresolved_math_markup" in bhashyam["review_reasons"]
    assert qa["counts"]["unresolved_math_passages_count"] == 1


def test_b4_qa_work_intro_titles_openers_and_bracketed_attribution_separation(tmp_path: Path):
    """
    QA Items 4 & 5: Book titles, discourse openers, bracketed translator/Anandagiri
    interpolations, and pre-Upodghata epigraphs on pp. 1-4 & p. 7 must NOT be attributed
    to Shankara's Bhashyam; genuine Upodghata ('The Lord created the universe...') is kept.
    """
    ocr_dir = tmp_path / "qa_attr"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    p1 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 1,
        "pdf_index_0based": 28,
        "pdf_page_1based": 29,
        "pdf_page_label": "",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p1",
        "text_lines": [
            {"text": "THE BHAGAVAD-GÎTÂ", "bbox": [22.0, 460.0, 1446.0, 604.0], "confidence": 0.99},
            {"text": "WITH", "bbox": [663.0, 640.0, 815.0, 673.0], "confidence": 0.88},
            {"text": "S'RÎ S'ANKARÂCHÂRYA'S COMMENTARY.", "bbox": [87.0, 711.0, 1388.0, 775.0], "confidence": 0.99},
            {"text": "11 ) 1 6 6 1 4", "bbox": [918.0, 837.0, 1385.0, 879.0], "confidence": 0.56},
            {"text": "INTRODUCTION.", "bbox": [504.0, 915.0, 1413.0, 969.0], "confidence": 0.94},
            {"text": "Nârâyana is beyond the Avyakta.", "bbox": [128.0, 1023.0, 955.0, 1076.0], "confidence": 0.99},
            {"text": "[This is a paurânic verse quoted here by the commentator. See Wilson's Vishnupurana.—(Anandagiri).]", "bbox": [24.0, 1341.0, 1447.0, 1391.0], "confidence": 0.99},
            {"text": "The twofold Vedic Religion.", "bbox": [260.0, 1500.0, 1200.0, 1550.0], "confidence": 0.99},
            {"text": "The Lord created the universe, and wishing to secure order therein created the Prajapatis.", "bbox": [24.0, 1620.0, 1447.0, 1670.0], "confidence": 0.99},
            {"text": "[The special stress laid here on Mâyâ is intended to impress this idea.—(A.)]", "bbox": [24.0, 1750.0, 1447.0, 1800.0], "confidence": 0.99},
        ],
        "warnings": [],
        "errors": [],
    }
    (pages_dir / "page_0001.json").write_text(json.dumps(p1), encoding="utf-8")

    parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    comms = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))

    # Only genuine Shankara Upodghata is in bhashyam_passages
    assert len(comms["bhashyam_passages"]) == 1
    assert comms["bhashyam_passages"][0]["derived_text"].startswith("The Lord created the universe")

    # Book titles & INTRODUCTION -> paratext_and_openers_staging_only
    paratext_texts = [p["derived_text"] for p in comms["paratext_and_openers_staging_only"]]
    assert "THE BHAGAVAD-GÎTÂ" in paratext_texts
    assert "S'RÎ S'ANKARÂCHÂRYA'S COMMENTARY." in paratext_texts

    # Bracketed commentator/Wilson note -> translator_intro_staging_only
    assert len(comms["translator_intro_staging_only"]) == 1
    assert "by the commentator" in comms["translator_intro_staging_only"][0]["derived_text"]

    # Bracketed (A.) note -> anandagiri_notes_staging_only
    assert len(comms["anandagiri_notes_staging_only"]) == 1
    assert "special stress laid here on Mâyâ" in comms["anandagiri_notes_staging_only"][0]["derived_text"]

    # Garbled invocation & pre-Upodghata epigraph -> unresolved_attribution_staging_only
    assert len(comms["unresolved_attribution_staging_only"]) >= 1
    assert all(u["needs_human_review"] is True for u in comms["unresolved_attribution_staging_only"])


def test_b4_qa_corrupted_ocr_flagging_and_ambiguous_header_retention(tmp_path: Path):
    """
    QA Items 5, 6, 8:
    - Corrupted OCR prose (modeled on p. 19 'consisting in \" ada widya', 'v. 113', '· Tell me')
      is preserved verbatim without LLM repair and flagged needs_human_review=True.
    - Ambiguous top-margin OCR ('ÌΙ' on p. 11) is retained in ambiguous_headers_retained_staging_only
      and flagged rather than silently discarded.
    - All staged records carry human_verification_status == 'pending_human_review'.
    """
    ocr_dir = tmp_path / "qa_corrupt_hdr"
    pages_dir = ocr_dir / "pages"
    pages_dir.mkdir(parents=True)

    p19 = {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": 19,
        "pdf_index_0based": 46,
        "pdf_page_1based": 47,
        "pdf_page_label": "19",
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "p19",
        "text_lines": [
            {"text": "ÌΙ", "bbox": [1469.0, 100.0, 1532.0, 135.0], "confidence": 0.54},
            {"text": "SINTH' : 10G4.", "bbox": [589.0, 97.0, 967.0, 136.0], "confidence": 0.78},
            {"text": "Dis. II.", "bbox": [75.0, 98.0, 240.0, 138.0], "confidence": 0.99},
            {"text": "called godly daiva, consisting in \" ada widya upasana.", "bbox": [65.0, 350.0, 1502.0, 413.0], "confidence": 0.88},
            {"text": "· Tell me conclusively that which is the better of the two v. 113.", "bbox": [65.0, 450.0, 1502.0, 505.0], "confidence": 0.86},
        ],
        "warnings": [],
        "errors": [],
    }
    (pages_dir / "page_0019.json").write_text(json.dumps(p19), encoding="utf-8")

    qa = parse_mod.parse_saved_ocr_pages(input_dir=ocr_dir, partial=True)
    comms = json.loads((ocr_dir / "commentaries_1901.json").read_text(encoding="utf-8"))

    # Dis. II. was unambiguously excluded; 'ÌΙ' and 'SINTH' : 10G4.' were RETAINED & flagged
    assert qa["counts"]["headers_stripped_total"] == 1
    ambig = comms["ambiguous_headers_retained_staging_only"]
    assert len(ambig) == 2
    assert {a["raw_ocr_text"] for a in ambig} == {"ÌΙ", "SINTH' : 10G4."}
    assert all(a["needs_human_review"] is True for a in ambig)
    assert all(a["human_verification_status"] == "pending_human_review" for a in ambig)

    # Corrupted p. 19 prose is preserved verbatim and flagged for human review
    b = comms["bhashyam_passages"][0]
    assert 'consisting in " ada widya' in b["derived_text"]
    assert "v. 113." in b["derived_text"]
    assert b["needs_human_review"] is True
    assert len(b["ocr_corruption_signals"]) >= 2
    assert b["human_verification_status"] == "pending_human_review"


# ---------------------------------------------------------------------------
# Indented Scriptural Quotations in Bhashyam Regression Tests (Page 5 Bug Fix)
# ---------------------------------------------------------------------------


def _make_bhashyam_test_page(printed_page: int, text_lines: list) -> dict:
    return {
        "schema_version": "sastri_1901_ocr_page_v1",
        "printed_page": printed_page,
        "pdf_index_0based": printed_page + 27,
        "pdf_page_1based": printed_page + 28,
        "pdf_page_label": str(printed_page),
        "source_pdf_sha256": "abc",
        "dpi": 300,
        "page_width_px": 1730,
        "page_height_px": 2713,
        "ocr_engine": "surya-ocr",
        "ocr_version": "0.17.1",
        "ocr_mode": "ocr_only_det_rec",
        "processing_sec": 70.0,
        "status": "completed",
        "raw_text": "\n".join(ln["text"] for ln in text_lines),
        "text_lines": text_lines,
        "warnings": [],
        "errors": [],
    }


def test_b4_page5_three_indented_quotations_and_upodghata_attribution():
    """
    Regression test against the real printed page 5 OCR checkpoint (Upodghata):
    1. Quotation following 'the Lord says in the Anu-Gîtâ* as follows:'
    2. Quotation following 'In the same place it is also said:'
    3. Opening line of Gita 18.66 following 'Here also at the end Arjuna is thus exhorted:'
    All three indented scriptural quotations must remain in the Shankara Bhashyam
    passage (not misclassified as sub_headings), preserving raw OCR text, reading
    order, page provenance, and Upodghata attribution.
    """
    p5_path = (
        Path(__file__).resolve().parents[1]
        / "staging"
        / "sastri_1901_ocr"
        / "pages"
        / "page_0005.json"
    )
    if not p5_path.exists():
        pytest.skip("Real page_0005.json checkpoint not present")

    raw_bytes_before = p5_path.read_bytes()
    p5_ckpt = json.loads(raw_bytes_before.decode("utf-8"))
    cfg = parse_mod.GeometryConfig()

    seg = parse_mod.segment_page(
        p5_ckpt,
        active_discourse=None,
        active_verse_id=None,
        cfg=cfg,
        seen_upodghata_start=True,
    )

    # Raw OCR checkpoint must remain byte-for-byte untouched
    assert p5_path.read_bytes() == raw_bytes_before

    # None of the three quotations may be misclassified into sub_headings
    assert seg["sub_headings"] == []

    # Single continuous Upodghata Bhashyam block with zero orphaned closing fragments
    assert len(seg["bhashyam_blocks"]) == 1
    b = seg["bhashyam_blocks"][0]

    # Attribution & human verification invariants preserved
    assert b["content_type"] == "shankara_bhashyam_translation"
    assert b["granularity"] == "work_intro"
    assert b["commentator"] == "Adi Shankaracharya"
    assert b["translator"] == "Alladi Mahadeva Sastri"
    assert b["human_verification_status"] == "pending_human_review"
    assert b["is_complete"] is True
    assert b["completeness_status"] == "complete"
    assert b["page_start"] == 5 and b["page_end"] == 5

    derived = b["derived_text"]
    raw_ocr = b["raw_ocr_text"]

    # Case 1: Anu-Gita quotation preserved intact in reading order
    q1_intro = "the Lord says in the Anu-Gîtâ* as follows:"
    q1_body = (
        '"That religion, indeed, is quite sufficient for '
        "the realisation of the state of Brahman, "
        'the Absolute." (Asv. Parva xvi. 12.)'
    )
    assert f"{q1_intro} {q1_body}" in derived
    assert '"That religion, indeed, is quite sufficient for' in raw_ocr
    assert "the realisation of the state of Brahman," in raw_ocr

    # Case 2: Second Anu-Gita quotation preserved intact in reading order
    q2_intro = "In the same place it is also said:"
    q2_body = (
        '"He is without merit and without sin, without '
        "weal and woe,—he who is absorbed in the one "
        'seat, silent and thinking nothing."'
    )
    assert f"{q2_intro} {q2_body}" in derived
    assert '"He is without merit and without sin, without' in raw_ocr
    assert "weal and woe,—he who is absorbed in the one" in raw_ocr

    # Case 3: Gita 18.66 opening line + closing citation preserved intact
    q3_intro = "Here also at the end Arjuna is thus exhorted:"
    q3_body = '"Abandoning all dharmas, come to Me alone for shelter." (xviii. 66).'
    assert f"{q3_intro} {q3_body}" in derived
    assert '"Abandoning all dharmas, come to Me alone' in raw_ocr

    # Bonus: 4th quotation + italic Ibid. citation preserved verbatim in raw OCR
    assert '"Knowledge is characterised by renunciation." (Ibid. xliii. 26.)' in derived
    assert "(<i>Ibid.</i> xliii. 26.)" in raw_ocr


def test_b4_centered_genuine_section_heading_remains_heading():
    """
    A centered genuine section heading (uppercase start, terminal '.', preceded by a
    completed paragraph and outside quotation context) must remain classified as a
    heading and flush the preceding Bhashyam passage.
    """
    ckpt = _make_bhashyam_test_page(
        27,
        [
            {"text": "Dis. II.", "bbox": [60.0, 110.0, 220.0, 155.0], "confidence": 0.99},
            {"text": "Thus the distinction between the Self and the non-Self is explained clearly.", "bbox": [53.0, 300.0, 1476.0, 348.0], "confidence": 0.99},
            {"text": "This concludes the preliminary remarks on the nature of the body and soul.", "bbox": [53.0, 370.0, 1476.0, 418.0], "confidence": 0.99},
            {"text": "The Real and the Unreal.", "bbox": [460.0, 460.0, 1070.0, 505.0], "confidence": 0.99},
            {"text": "Now the Lord proceeds to explain what is real and what is unreal in detail.", "bbox": [53.0, 550.0, 1476.0, 598.0], "confidence": 0.99},
            {"text": "That which never changes its nature is called the Real by the wise.", "bbox": [53.0, 620.0, 1476.0, 668.0], "confidence": 0.99},
        ],
    )
    seg = parse_mod.segment_page(
        ckpt, active_discourse=2, active_verse_id="GITA_02_015", cfg=parse_mod.GeometryConfig()
    )
    assert seg["sub_headings"] == ["The Real and the Unreal."]
    assert len(seg["bhashyam_blocks"]) == 2
    assert "The Real and the Unreal." not in seg["bhashyam_blocks"][0]["derived_text"]
    assert "The Real and the Unreal." not in seg["bhashyam_blocks"][1]["derived_text"]


def test_b4_centered_quotation_without_preceding_colon_preserved():
    """
    A centered scriptural quotation NOT preceded by a colon (e.g. preceded by a
    period-terminated sentence or a quotation-introducing phrase whose colon was
    omitted) must still be preserved inside Bhashyam rather than dropped as a heading.
    """
    ckpt = _make_bhashyam_test_page(
        28,
        [
            {"text": "Dis. II.", "bbox": [60.0, 110.0, 220.0, 155.0], "confidence": 0.99},
            {"text": "This truth is confirmed by the Vedic revelation itself in many passages.", "bbox": [53.0, 300.0, 1476.0, 348.0], "confidence": 0.99},
            {"text": "Indeed, the Sruti declares in the Upanishad", "bbox": [53.0, 370.0, 1476.0, 418.0], "confidence": 0.99},
            {"text": '"Knowledge is characterised by renunciation."', "bbox": [220.0, 450.0, 1310.0, 498.0], "confidence": 0.99},
            {"text": "And again, without any colon after a full stop.", "bbox": [53.0, 540.0, 1476.0, 588.0], "confidence": 0.99},
            {"text": '"That Thou Art, O Svetaketu."', "bbox": [350.0, 620.0, 1180.0, 668.0], "confidence": 0.99},
            {"text": "Hence liberation follows solely from right knowledge of the Self.", "bbox": [53.0, 700.0, 1476.0, 748.0], "confidence": 0.99},
        ],
    )
    seg = parse_mod.segment_page(
        ckpt, active_discourse=2, active_verse_id="GITA_02_016", cfg=parse_mod.GeometryConfig()
    )
    assert seg["sub_headings"] == []
    assert len(seg["bhashyam_blocks"]) == 1
    derived = seg["bhashyam_blocks"][0]["derived_text"]
    assert '"Knowledge is characterised by renunciation."' in derived
    assert '"That Thou Art, O Svetaketu."' in derived


def test_b4_quotation_spanning_multiple_ocr_blocks_and_closing_citation():
    """
    A multi-block centered quotation (spanning 3 separate OCR lines with an open
    quote) followed by its closing scriptural citation on a separate block must stay
    together inside the same Bhashyam passage in exact reading order.
    """
    ckpt = _make_bhashyam_test_page(
        29,
        [
            {"text": "Dis. II.", "bbox": [60.0, 110.0, 220.0, 155.0], "confidence": 0.99},
            {"text": "Accordingly, with reference to the immutable Self, the Sruti says:", "bbox": [53.0, 300.0, 1476.0, 348.0], "confidence": 0.99},
            {"text": '"He is without merit and without sin, without', "bbox": [215.0, 380.0, 1315.0, 428.0], "confidence": 0.99},
            {"text": "weal and woe,—he who is absorbed in the one", "bbox": [216.0, 450.0, 1316.0, 498.0], "confidence": 0.99},
            {"text": 'seat, silent and thinking nothing."', "bbox": [217.0, 520.0, 1310.0, 568.0], "confidence": 0.99},
            {"text": "(<i>Ibid.</i> xliii. 26.)", "bbox": [480.0, 590.0, 1050.0, 638.0], "confidence": 0.95},
            {"text": "Therefore the wise man renounces all egoistic works and rests in Brahman.", "bbox": [53.0, 670.0, 1476.0, 718.0], "confidence": 0.99},
        ],
    )
    seg = parse_mod.segment_page(
        ckpt, active_discourse=2, active_verse_id="GITA_02_017", cfg=parse_mod.GeometryConfig()
    )
    assert seg["sub_headings"] == []
    assert len(seg["bhashyam_blocks"]) == 1
    b = seg["bhashyam_blocks"][0]
    expected_span = (
        'Accordingly, with reference to the immutable Self, the Sruti says: '
        '"He is without merit and without sin, without '
        "weal and woe,—he who is absorbed in the one "
        'seat, silent and thinking nothing." '
        "(Ibid. xliii. 26.) "
        "Therefore the wise man renounces all egoistic works and rests in Brahman."
    )
    assert b["derived_text"] == expected_span
    assert "(<i>Ibid.</i> xliii. 26.)" in b["raw_ocr_text"]
    assert b["is_complete"] is True


def test_b4_ambiguous_centered_line_retained_and_flagged_for_review():
    """
    Requirement 7: When a centered line cannot be confidently classified as either a
    genuine heading or an explicit quotation (e.g. uppercase start, no quotes, no
    preceding colon, no terminal punctuation), it must NOT be silently discarded
    from Bhashyam; it must be retained and flagged for human review.
    """
    ckpt = _make_bhashyam_test_page(
        30,
        [
            {"text": "Dis. II.", "bbox": [60.0, 110.0, 220.0, 155.0], "confidence": 0.99},
            {"text": "The Self is free from all modifications of the body and mind.", "bbox": [53.0, 300.0, 1476.0, 348.0], "confidence": 0.99},
            {"text": "The Self is unborn and eternal", "bbox": [380.0, 390.0, 1150.0, 438.0], "confidence": 0.99},
            {"text": "Thus it is established that the Self is immutable in all three periods of time.", "bbox": [53.0, 480.0, 1476.0, 528.0], "confidence": 0.99},
        ],
    )
    seg = parse_mod.segment_page(
        ckpt, active_discourse=2, active_verse_id="GITA_02_018", cfg=parse_mod.GeometryConfig()
    )
    assert seg["sub_headings"] == []
    assert len(seg["bhashyam_blocks"]) == 1
    b = seg["bhashyam_blocks"][0]
    assert "The Self is unborn and eternal" in b["derived_text"]
    assert b["needs_human_review"] is True
    assert "ambiguous_centered_line_retained_in_bhashyam" in b["review_reasons"]
    assert "ambiguous_centered_line_retained_in_bhashyam" in b["machine_classification"]["auto_flags"]
    assert b["human_verification_status"] == "pending_human_review"


# ---------------------------------------------------------------------------
# Chunk 2 QA Investigation Regression Tests (pp. 97-192)
# ---------------------------------------------------------------------------


def test_b4_chunk2_p97_gita_3_31_bhashyam_boundary_and_footer_signature():
    """
    Chunk 2 QA Issues 2 & 3 on real printed page 97:
    - GITA_03_031 must end cleanly at 'are liberated from actions.' (is_complete=True)
      and must NOT swallow the Bhashyam first line 'Men who always follow this teaching of Mine without'.
    - The GITA_03_031 Bhashyam passage must begin cleanly with that opening line.
    - The bottom printer signature '13' (y0=2436/2713=0.8979) must be stripped as a footer
      and must NOT leak into GITA_03_032 Bhashyam prose.
    """
    p97_path = (
        Path(__file__).resolve().parents[1]
        / "staging"
        / "sastri_1901_ocr"
        / "pages"
        / "page_0097.json"
    )
    if not p97_path.exists():
        pytest.skip("Real page_0097.json checkpoint not present")

    raw_bytes = p97_path.read_bytes()
    ckpt = json.loads(raw_bytes.decode("utf-8"))
    seg = parse_mod.segment_page(
        ckpt,
        active_discourse=3,
        active_verse_id="GITA_03_029",
        cfg=parse_mod.GeometryConfig(),
        last_sastri_verse_num=29,
    )
    assert p97_path.read_bytes() == raw_bytes

    v31 = [v for v in seg["verses"] if v["canonical_verse_id"] == "GITA_03_031"]
    assert len(v31) == 1
    assert v31[0]["is_complete"] is True
    assert v31[0]["derived_text"].endswith("are liberated from actions.")
    assert "Men who always follow this teaching of Mine without" not in v31[0]["derived_text"]

    b31 = [b for b in seg["bhashyam_blocks"] if b["verse_id"] == "GITA_03_031"]
    assert len(b31) == 1
    assert b31[0]["derived_text"].startswith(
        "Men who always follow this teaching of Mine without cavilling"
    )

    assert "13" in [f.strip() for f in seg["footers_stripped"]]
    b32 = [b for b in seg["bhashyam_blocks"] if b["verse_id"] == "GITA_03_032"]
    assert len(b32) == 1
    assert "13" not in b32[0]["derived_text"]


def test_b4_chunk2_duplicate_conflicts_preserved_without_auto_rewrite():
    """
    Chunk 2 QA Issue 1 on real printed pages 179 and 185:
    - Do NOT auto-rewrite OCR '20.' on p. 179 (actually printed 26.) or printer's
      duplicate '40.' on p. 185 (actually Gita 6.41). Preserve raw OCR text verbatim.
    - On p. 179, the Bhashyam opening line 'Sound and other objects are the causes which make the'
      must NOT leak into the verse block; it must begin the Bhashyam block cleanly.
    """
    pages_dir = Path(__file__).resolve().parents[1] / "staging" / "sastri_1901_ocr" / "pages"
    p179_path = pages_dir / "page_0179.json"
    p185_path = pages_dir / "page_0185.json"
    if not (p179_path.exists() and p185_path.exists()):
        pytest.skip("Real p.179 / p.185 checkpoints not present")

    cfg = parse_mod.GeometryConfig()
    seg179 = parse_mod.segment_page(
        json.loads(p179_path.read_text(encoding="utf-8")),
        active_discourse=6,
        active_verse_id="GITA_06_023",
        cfg=cfg,
        last_sastri_verse_num=23,
    )
    # Raw OCR '20.' preserved (not silently rewritten to 26), and Bhashyam line cleanly separated
    v_p179_last = seg179["verses"][-1]
    assert v_p179_last["sastri_verse_number"] == 20
    assert v_p179_last["derived_text"].endswith("under the control of the Self.")
    assert "Sound and other objects" not in v_p179_last["derived_text"]
    assert v_p179_last["is_complete"] is True
    assert seg179["bhashyam_blocks"][-1]["derived_text"].startswith(
        "Sound and other objects are the causes which make the"
    )

    seg185 = parse_mod.segment_page(
        json.loads(p185_path.read_text(encoding="utf-8")),
        active_discourse=6,
        active_verse_id="GITA_06_040",
        cfg=cfg,
        last_sastri_verse_num=40,
    )
    # Printer's duplicate '40.' preserved (not silently rewritten to 41)
    assert seg185["verses"][0]["sastri_verse_number"] == 40
    assert seg185["verses"][0]["raw_ocr_text"].startswith("40. Having attained")


def test_b4_chunk2_hyphenated_verse_continuation_and_post_verse_colon_flush():
    """
    Chunk 2 QA Issue 4:
    - Hyphenated verse line ('know-' + 'ledge and wisdom...') on p. 172 (GITA_06_008)
      continues cleanly in the verse even when OCR shifts x0 slightly left.
    - Post-verse colon transition ('This is a well-known fact:') on p. 182 (GITA_06_033)
      flushes the completed verse and stays in Bhashyam.
    """
    pages_dir = Path(__file__).resolve().parents[1] / "staging" / "sastri_1901_ocr" / "pages"
    p172_path = pages_dir / "page_0172.json"
    p182_path = pages_dir / "page_0182.json"
    if not (p172_path.exists() and p182_path.exists()):
        pytest.skip("Real p.172 / p.182 checkpoints not present")

    cfg = parse_mod.GeometryConfig()
    seg172 = parse_mod.segment_page(
        json.loads(p172_path.read_text(encoding="utf-8")),
        active_discourse=6,
        active_verse_id="GITA_06_005",
        cfg=cfg,
        last_sastri_verse_num=5,
    )
    v6_8 = [v for v in seg172["verses"] if v["canonical_verse_id"] == "GITA_06_008"]
    assert len(v6_8) == 1
    assert "knowledge and wisdom" in v6_8[0]["derived_text"]
    assert v6_8[0]["is_complete"] is True

    seg182 = parse_mod.segment_page(
        json.loads(p182_path.read_text(encoding="utf-8")),
        active_discourse=6,
        active_verse_id="GITA_06_032",
        cfg=cfg,
        last_sastri_verse_num=32,
    )
    v6_33 = [v for v in seg182["verses"] if v["canonical_verse_id"] == "GITA_06_033"]
    assert len(v6_33) == 1
    assert v6_33[0]["is_complete"] is True
    assert "This is a well-known fact:" not in v6_33[0]["derived_text"]
    b6_33 = [b for b in seg182["bhashyam_blocks"] if b["verse_id"] == "GITA_06_033"]
    assert any("This is a well-known fact:" in b["derived_text"] for b in b6_33)


# ---------------------------------------------------------------------------
# Chunk 3 Parser Fixes Regression Tests (pp. 193-288)
# ---------------------------------------------------------------------------


def test_b4_chunk3_verse_heavy_margin_estimation_p240_p251_p254_and_cross_page_p243_244():
    """
    Chunk 3 Fix 1: _estimate_body_margins() on verse-heavy pages (pp. 240, 251, 254)
    must anchor body_x0 to full-width / flush-left Bhashyam prose so verses are never
    truncated after line 1, and cross-page verse continuations (p. 239->240, p. 243->244)
    attach cleanly.
    """
    pages_dir = Path(__file__).resolve().parents[1] / "staging" / "sastri_1901_ocr" / "pages"
    needed = [pages_dir / f"page_{pg:04d}.json" for pg in (240, 244, 251, 254)]
    if not all(p.exists() for p in needed):
        pytest.skip("Real Chunk 3 checkpoints not present")

    cfg = parse_mod.GeometryConfig()

    # p. 240: 10.12-13 continuation + 10.14..10.17 all complete
    seg240 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0240.json").read_text(encoding="utf-8")),
        active_discourse=10,
        active_verse_id="GITA_10_012",
        cfg=cfg,
        expect_verse_continuation=True,
        last_sastri_verse_num=13,
    )
    assert len(seg240["leading_verse_continuation_lines"]) == 4
    assert [v["canonical_verse_id"] for v in seg240["verses"]] == [
        "GITA_10_014",
        "GITA_10_015",
        "GITA_10_016",
        "GITA_10_017",
    ]
    assert all(v["is_complete"] is True for v in seg240["verses"])

    # p. 244: leading lowercase continuation of 10.29 from p. 243
    seg244 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0244.json").read_text(encoding="utf-8")),
        active_discourse=10,
        active_verse_id="GITA_10_029",
        cfg=cfg,
        expect_verse_continuation=True,
        last_sastri_verse_num=29,
    )
    assert len(seg244["leading_verse_continuation_lines"]) == 2
    assert "Yama of controllers." in seg244["leading_verse_continuation_lines"][-1]["text"]

    # p. 251: 11.15 complete
    seg251 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0251.json").read_text(encoding="utf-8")),
        active_discourse=11,
        active_verse_id="GITA_11_011",
        cfg=cfg,
        last_sastri_verse_num=11,
    )
    v11_15 = [v for v in seg251["verses"] if v["canonical_verse_id"] == "GITA_11_015"]
    assert len(v11_15) == 1
    assert v11_15[0]["is_complete"] is True
    assert v11_15[0]["derived_text"].endswith("and heavenly serpents.")

    # p. 254: 11.22..11.25 all complete, no leaked 'Many colours;' gloss in 11.24
    seg254 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0254.json").read_text(encoding="utf-8")),
        active_discourse=11,
        active_verse_id="GITA_11_021",
        cfg=cfg,
        last_sastri_verse_num=21,
    )
    assert [v["canonical_verse_id"] for v in seg254["verses"]] == [
        "GITA_11_022",
        "GITA_11_023",
        "GITA_11_024",
        "GITA_11_025",
    ]
    assert all(v["is_complete"] is True for v in seg254["verses"])
    assert "Many colours;" not in seg254["verses"][2]["derived_text"]


def test_b4_chunk3_post_verse_bhashyam_boundaries_p197_p225_p250_p256():
    """
    Chunk 3 Fix 2: Post-verse Shankara Bhashyam boundary detection cleanly separates
    commentary opening lines and multi-word glosses from verses on pp. 197, 225, 250, 256.
    """
    pages_dir = Path(__file__).resolve().parents[1] / "staging" / "sastri_1901_ocr" / "pages"
    needed = [pages_dir / f"page_{pg:04d}.json" for pg in (197, 225, 250, 256)]
    if not all(p.exists() for p in needed):
        pytest.skip("Real Chunk 3 checkpoints not present")

    cfg = parse_mod.GeometryConfig()

    # p. 197: 7.23 ends at 'My devotees come unto Me.'; outer speck '7' isolated
    seg197 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0197.json").read_text(encoding="utf-8")),
        active_discourse=7,
        active_verse_id="GITA_07_022",
        cfg=cfg,
        last_sastri_verse_num=22,
    )
    v7_23 = [v for v in seg197["verses"] if v["canonical_verse_id"] == "GITA_07_023"][0]
    assert v7_23["is_complete"] is True
    assert v7_23["derived_text"].endswith("My devotees come unto Me.")
    b7_23 = [b for b in seg197["bhashyam_blocks"] if b["verse_id"] == "GITA_07_023"][0]
    assert b7_23["derived_text"].startswith("Though there is the same amount of exertion")
    assert any(s["original_text"].strip() == "7" for s in seg197["margin_specks_excluded"])

    # p. 225: 9.17 ends at 'the Yajus also.'; 'The dispenser:' stays in Bhashyam
    seg225 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0225.json").read_text(encoding="utf-8")),
        active_discourse=9,
        active_verse_id="GITA_09_015",
        cfg=cfg,
        last_sastri_verse_num=15,
    )
    v9_17 = [v for v in seg225["verses"] if v["canonical_verse_id"] == "GITA_09_017"][0]
    assert v9_17["is_complete"] is True
    assert v9_17["derived_text"].endswith("the Yajus also.")
    b9_17 = [b for b in seg225["bhashyam_blocks"] if b["verse_id"] == "GITA_09_017"][0]
    assert b9_17["derived_text"].startswith("The dispenser: of the fruits of action.")

    # p. 250: 11.10 ends at 'weapons held up;'; 'Such a form He showed.' stays in Bhashyam
    seg250 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0250.json").read_text(encoding="utf-8")),
        active_discourse=11,
        active_verse_id="GITA_11_008",
        cfg=cfg,
        last_sastri_verse_num=8,
    )
    v11_10 = [v for v in seg250["verses"] if v["canonical_verse_id"] == "GITA_11_010"][0]
    assert v11_10["derived_text"].endswith("weapons held up;")
    assert "Such a form He showed." not in v11_10["derived_text"]
    b11_10 = [b for b in seg250["bhashyam_blocks"] if b["verse_id"] == "GITA_11_010"][0]
    assert b11_10["derived_text"].startswith("Such a form He showed.")

    # p. 256: 11.32 ends at 'shall live.'; 'Warriors; Bhishma...' stays in Bhashyam
    seg256 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0256.json").read_text(encoding="utf-8")),
        active_discourse=11,
        active_verse_id="GITA_11_031",
        cfg=cfg,
        last_sastri_verse_num=31,
    )
    v11_32 = [v for v in seg256["verses"] if v["canonical_verse_id"] == "GITA_11_032"][0]
    assert v11_32["is_complete"] is True
    assert v11_32["derived_text"].endswith("shall live.")
    b11_32 = [b for b in seg256["bhashyam_blocks"] if b["verse_id"] == "GITA_11_032"][0]
    assert b11_32["derived_text"].startswith("Warriors; Bhishma, Drona, Karna and others.")


def test_b4_chunk3_ornamental_tailpieces_and_bottom_smudge_audited():
    """
    Chunk 3 Fix 3: Ornamental end-of-discourse tailpieces (pp. 233, 276), opener
    headpiece graphic (p. 248), and bottom-margin smudge (p. 259 '40446') are isolated
    and audited with explicit exclusion_reason and printed_page provenance.
    """
    pages_dir = Path(__file__).resolve().parents[1] / "staging" / "sastri_1901_ocr" / "pages"
    needed = [pages_dir / f"page_{pg:04d}.json" for pg in (233, 248, 259, 276)]
    if not all(p.exists() for p in needed):
        pytest.skip("Real Chunk 3 checkpoints not present")

    cfg = parse_mod.GeometryConfig()

    seg233 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0233.json").read_text(encoding="utf-8")),
        active_discourse=9,
        active_verse_id="GITA_09_033",
        cfg=cfg,
        last_sastri_verse_num=33,
    )
    assert any(
        s["exclusion_reason"] == "ornamental_tailpiece_ocr_artifact" and s["printed_page"] == 233
        for s in seg233["margin_specks_excluded"]
    )
    assert seg233["bhashyam_blocks"][-1]["is_complete"] is True

    seg248 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0248.json").read_text(encoding="utf-8")),
        active_discourse=10,
        active_verse_id="GITA_10_042",
        cfg=cfg,
        last_sastri_verse_num=42,
    )
    assert any(
        s["exclusion_reason"] == "ornamental_headpiece_ocr_artifact" and s["printed_page"] == 248
        for s in seg248["margin_specks_excluded"]
    )

    seg259 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0259.json").read_text(encoding="utf-8")),
        active_discourse=11,
        active_verse_id="GITA_11_038",
        cfg=cfg,
        last_sastri_verse_num=38,
    )
    assert any(
        s["exclusion_reason"] == "bottom_margin_ocr_smudge_artifact"
        and s["original_text"].strip() == "40446"
        and s["printed_page"] == 259
        for s in seg259["margin_specks_excluded"]
    )
    v11_40 = [v for v in seg259["verses"] if v["canonical_verse_id"] == "GITA_11_040"][0]
    assert v11_40["is_complete"] is True
    assert "40446" not in v11_40["derived_text"]

    seg276 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0276.json").read_text(encoding="utf-8")),
        active_discourse=12,
        active_verse_id="GITA_12_019",
        cfg=cfg,
        last_sastri_verse_num=19,
    )
    assert any(
        s["exclusion_reason"] == "ornamental_tailpiece_ocr_artifact" and s["printed_page"] == 276
        for s in seg276["margin_specks_excluded"]
    )
    assert seg276["bhashyam_blocks"][-1]["is_complete"] is True


def test_b4_chunk3_corroborated_opening_one_recovery_p166_and_p265():
    """
    Chunk 3 Fix 4: Corroborated Discourse-opening 'I.' -> 1 OCR variant recovers
    GITA_06_001 (p. 166) and GITA_12_001 (p. 265), preserves raw OCR 'I.' verbatim,
    and flags ocr_verse_number_variant_inferred for human review.
    """
    pages_dir = Path(__file__).resolve().parents[1] / "staging" / "sastri_1901_ocr" / "pages"
    p166 = pages_dir / "page_0166.json"
    p265 = pages_dir / "page_0265.json"
    if not (p166.exists() and p265.exists()):
        pytest.skip("Real p.166 / p.265 checkpoints not present")

    cfg = parse_mod.GeometryConfig()
    seg166 = parse_mod.segment_page(
        json.loads(p166.read_text(encoding="utf-8")),
        active_discourse=6,
        active_verse_id=None,
        cfg=cfg,
        last_sastri_verse_num=None,
    )
    v6_1 = [v for v in seg166["verses"] if v["canonical_verse_id"] == "GITA_06_001"]
    assert len(v6_1) == 1
    assert v6_1[0]["raw_ocr_text"].startswith("I. He who")
    assert "ocr_verse_number_variant_inferred" in v6_1[0]["review_reasons"]
    assert v6_1[0]["needs_human_review"] is True
    assert v6_1[0]["human_verification_status"] == "pending_human_review"

    seg265 = parse_mod.segment_page(
        json.loads(p265.read_text(encoding="utf-8")),
        active_discourse=11,
        active_verse_id="GITA_11_055",
        cfg=cfg,
        last_sastri_verse_num=55,
    )
    v12_1 = [v for v in seg265["verses"] if v["canonical_verse_id"] == "GITA_12_001"]
    assert len(v12_1) == 1
    assert v12_1[0]["raw_ocr_text"].startswith("I. Those devotees")
    assert "ocr_verse_number_variant_inferred" in v12_1[0]["review_reasons"]
    assert v12_1[0]["needs_human_review"] is True
    assert v12_1[0]["human_verification_status"] == "pending_human_review"


def test_b4_chunk3_p266_repetition_loop_and_script_bleed_flagged_without_rewrite():
    """
    Chunk 3 Fix 5: Blurred p. 266 scan produces neural repetition loop and Arabic
    script bleed; both are deterministically flagged without rewriting raw OCR.
    """
    sigs = parse_mod.detect_ocr_corruption_signals(
        "in the second of the second of the second of the second of the second",
        [0.93],
    )
    assert "ocr_repetition_loop_hallucination" in sigs

    p266_path = (
        Path(__file__).resolve().parents[1]
        / "staging"
        / "sastri_1901_ocr"
        / "pages"
        / "page_0266.json"
    )
    if not p266_path.exists():
        pytest.skip("Real page_0266.json checkpoint not present")

    raw_bytes = p266_path.read_bytes()
    seg266 = parse_mod.segment_page(
        json.loads(raw_bytes.decode("utf-8")),
        active_discourse=12,
        active_verse_id="GITA_12_001",
        cfg=parse_mod.GeometryConfig(),
        last_sastri_verse_num=1,
    )
    assert p266_path.read_bytes() == raw_bytes

    b_last = seg266["bhashyam_blocks"][-1]
    assert "ocr_repetition_loop_hallucination" in b_last["review_reasons"]
    assert "ocr_unexpected_script_bleed" in b_last["review_reasons"]
    assert b_last["needs_human_review"] is True
    assert b_last["human_verification_status"] == "pending_human_review"


def test_b4_chunk3_unaffected_pages_p227_p229_p232_and_p247_duplicate_preserved():
    """
    Verify unaffected Chunk 3 pages (pp. 227, 229, 232) remain clean with zero
    regressions, and p. 247 retains both printed '42.' verses without auto-rewriting.
    """
    pages_dir = Path(__file__).resolve().parents[1] / "staging" / "sastri_1901_ocr" / "pages"
    needed = [pages_dir / f"page_{pg:04d}.json" for pg in (227, 229, 232, 247)]
    if not all(p.exists() for p in needed):
        pytest.skip("Real Chunk 3 checkpoints not present")

    cfg = parse_mod.GeometryConfig()
    for pg, last_v in ((227, 19), (229, 23), (232, 29)):
        seg = parse_mod.segment_page(
            json.loads((pages_dir / f"page_{pg:04d}.json").read_text(encoding="utf-8")),
            active_discourse=9,
            active_verse_id=f"GITA_09_{last_v:03d}",
            cfg=cfg,
            last_sastri_verse_num=last_v,
        )
        assert seg["verses"]
        assert all(v["is_complete"] is True for v in seg["verses"])

    seg247 = parse_mod.segment_page(
        json.loads((pages_dir / "page_0247.json").read_text(encoding="utf-8")),
        active_discourse=10,
        active_verse_id="GITA_10_040",
        cfg=cfg,
        last_sastri_verse_num=40,
    )
    assert len(seg247["verses"]) == 2
    assert [v["sastri_verse_number"] for v in seg247["verses"]] == [42, 42]
    assert [v["canonical_verse_id"] for v in seg247["verses"]] == [
        "GITA_10_042",
        "GITA_10_042",
    ]
    assert seg247["bhashyam_blocks"][-1]["is_complete"] is True
