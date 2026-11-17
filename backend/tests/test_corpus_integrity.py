import os
import sqlite3
import pytest
from pathlib import Path

from corpus_schema import DEFAULT_DB_PATH, to_ascii_iast, normalize_devanagari
from ingest_corpus import BlockedCorpusError, ingest_shukla_yajur_veda

@pytest.fixture(scope="module")
def db_conn():
    conn = sqlite3.connect(DEFAULT_DB_PATH)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()

# Test 1: FTS5 External-Content Schema & Synchronization Triggers
def test_fts5_external_content_and_triggers(db_conn):
    c = db_conn.cursor()
    
    # 1. Check table existence and row counts
    v_count = c.execute("SELECT count(*) FROM verses").fetchone()[0]
    fts_count = c.execute("SELECT count(*) FROM verses_fts").fetchone()[0]
    assert v_count == 97924, f"Expected 97,924 verses, got {v_count}"
    assert fts_count == 97924, f"Expected 97,924 FTS rows, got {fts_count}"
    
    # 2. Check FTS5 column definitions & id unindexed
    row = c.execute("SELECT id, source_reference, sanskrit FROM verses_fts LIMIT 1").fetchone()
    assert row["id"] is not None
    assert row["source_reference"] is not None
    
    # 3. Test insert trigger
    test_id = "TEST_GITA_99_999"
    c.execute("""
        INSERT INTO verses (
            id, scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num, sequence_order,
            sanskrit, sanskrit_norm, transliteration, transliteration_ascii, padachheda, word_meaning,
            translation, commentary, language, source_id, source_reference, translator,
            source_status, translation_status, data_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        test_id, "GITA", "test_ed", "99", 99, "999", 999,
        "परीक्षार्थं संस्कृत श्लोकः", "परीक्षार्थ संस्कृत श्लोक", "parīkṣārthaṃ saṃskṛta ślokaḥ", "pariksartham samskrta slokah", None, "",
        "", None, "sa", "test_src", "Test Gita 99.999", "",
        "local_present_unverified", "missing", "sanskrit_only"
    ))
    
    fts_match = c.execute("SELECT count(*) FROM verses_fts WHERE id = ?", (test_id,)).fetchone()[0]
    assert fts_match == 1, "verses_ai trigger failed to insert into verses_fts"
    
    # Check FTS5 integrity
    c.execute("INSERT INTO verses_fts(verses_fts) VALUES('integrity-check')")
    
    # 4. Test update trigger respecting CHECK constraint (data_status='unverified', translation_status='unverified_aligned')
    c.execute("""
        UPDATE verses
        SET translation = 'Test translation', translation_status = 'unverified_aligned', data_status = 'unverified'
        WHERE id = ?
    """, (test_id,))
    fts_updated = c.execute("SELECT translation FROM verses_fts WHERE id = ?", (test_id,)).fetchone()[0]
    assert fts_updated == "Test translation", "verses_au trigger failed to update verses_fts"
    c.execute("INSERT INTO verses_fts(verses_fts) VALUES('integrity-check')")
    
    # 5. Test delete trigger
    c.execute("DELETE FROM verses WHERE id = ?", (test_id,))
    fts_after_del = c.execute("SELECT count(*) FROM verses_fts WHERE id = ?", (test_id,)).fetchone()[0]
    assert fts_after_del == 0, "verses_ad trigger failed to delete from verses_fts"
    c.execute("INSERT INTO verses_fts(verses_fts) VALUES('integrity-check')")

# Test 2: Sanskrit Devanagari Combining Marks & IAST Tokenization
def test_fts5_sanskrit_and_iast_tokenization(db_conn):
    c = db_conn.cursor()
    
    # Verify Bhagavad Gita 2.48 matches with various Devanagari and IAST query tokens
    queries = [
        ('"योगस्थः"', "GITA_02_048"),
        ('"योगस्थ"', "GITA_02_048"),
        ('"कर्माणि"', "GITA_02_048"),
        ('"karmāṇi"', "GITA_02_048"),
        ('"karmani"', "GITA_02_048"),
        ('"dhanañjaya"', "GITA_02_048"),
        ('"dhananjaya"', "GITA_02_048"),
    ]
    
    for q, expected_id in queries:
        rows = c.execute(
            "SELECT v.id FROM verses_fts JOIN verses v ON verses_fts.rowid = v.rowid WHERE verses_fts MATCH ? AND v.scripture = 'GITA'",
            (q,)
        ).fetchall()
        matched_ids = [r[0] for r in rows]
        assert expected_id in matched_ids, f"FTS query {q} did not retrieve {expected_id} (got {matched_ids[:3]})"
        
    # Negative Precision Test: Querying 'रामो' must NOT false-match a verse containing only 'रामः'
    mem_conn = sqlite3.connect(":memory:")
    mem_c = mem_conn.cursor()
    mem_c.execute("CREATE VIRTUAL TABLE test_tok USING fts5(txt, tokenize=\"unicode61 remove_diacritics 0 categories 'L* N* M* Co'\")")
    mem_c.execute("INSERT INTO test_tok(txt) VALUES (?)", ("रामः वनं गच्छति",))
    
    # 'रामः' matches
    assert mem_c.execute("SELECT count(*) FROM test_tok WHERE test_tok MATCH '\"रामः\"'").fetchone()[0] == 1
    # 'रामो' must NOT match
    assert mem_c.execute("SELECT count(*) FROM test_tok WHERE test_tok MATCH '\"रामो\"'").fetchone()[0] == 0
    mem_conn.close()

# Test 3: Mahabharata Alignment Rejection of Ambiguous & Fuzzy Matches
def test_mahabharata_alignment_rejects_ambiguous_and_fuzzy(db_conn):
    c = db_conn.cursor()
    
    # 1. Total Mahabharata records
    mbh_total = c.execute("SELECT count(*) FROM verses WHERE scripture = 'MAHABHARATA'").fetchone()[0]
    assert mbh_total == 73821, f"Expected 73,821 MBH verses, got {mbh_total}"
    
    # 2. Check translation_status counts
    unverified_aligned = c.execute("SELECT count(*) FROM verses WHERE scripture = 'MAHABHARATA' AND translation_status = 'unverified_aligned'").fetchone()[0]
    missing = c.execute("SELECT count(*) FROM verses WHERE scripture = 'MAHABHARATA' AND translation_status = 'missing'").fetchone()[0]
    
    assert unverified_aligned == 93, f"Expected exactly 93 unique exact matches passing rejection filters, got {unverified_aligned}"
    assert missing == 73728, f"Expected 73,728 sanskrit_only records, got {missing}"
    
    # 3. Assert NO Mahabharata verse is marked 'verified_prose' or data_status='verified'
    verified_prose_count = c.execute("SELECT count(*) FROM verses WHERE scripture = 'MAHABHARATA' AND translation_status = 'verified_prose'").fetchone()[0]
    assert verified_prose_count == 0, f"Mahabharata must not have unreviewed verified_prose rows! (Found {verified_prose_count})"
    
    verified_data_count = c.execute("SELECT count(*) FROM verses WHERE scripture = 'MAHABHARATA' AND data_status = 'verified'").fetchone()[0]
    assert verified_data_count == 0, f"Mahabharata must not have data_status='verified'! (Found {verified_data_count})"
    
    # 4. Verify audit files exist
    logs_dir = Path(__file__).resolve().parent.parent / "logs"
    assert (logs_dir / "alignment_audit.log").exists(), "alignment_audit.log missing"
    assert (logs_dir / "alignment_candidates.jsonl").exists(), "alignment_candidates.jsonl missing"

# Test 4: Source Presence vs. Verification & word_gloss_only Status Separation
def test_source_and_translation_status_semantics(db_conn):
    c = db_conn.cursor()
    
    # 1. Bhagavad Gita check: all 701 must be 'word_gloss_only', 'unverified', and 'local_present_unverified'
    gita_stats = c.execute("""
        SELECT DISTINCT translation_status, data_status, source_status
        FROM verses
        WHERE scripture = 'GITA'
    """).fetchall()
    
    assert len(gita_stats) == 1, f"Expected uniform Gita status distribution, got {gita_stats}"
    trans_st, data_st, src_st = gita_stats[0]
    assert trans_st == "word_gloss_only", f"Gita translation_status must be 'word_gloss_only', got {trans_st}"
    assert data_st == "unverified", f"Gita data_status must be 'unverified', got {data_st}"
    assert src_st == "local_present_unverified", f"Gita source_status must be 'local_present_unverified', got {src_st}"
    
    gita_count = c.execute("SELECT count(*) FROM verses WHERE scripture = 'GITA'").fetchone()[0]
    assert gita_count == 701
    
    # 2. Ramayana check: local_prose_unverified vs missing
    ram_stats = dict(c.execute("""
        SELECT translation_status, count(*)
        FROM verses
        WHERE scripture = 'RAMAYANA'
        GROUP BY translation_status
    """).fetchall())
    
    assert ram_stats["local_prose_unverified"] == 19828
    assert ram_stats["missing"] == 3574
    
    # Assert zero rows in entire database violate the status invariants
    invalid_rows = c.execute("""
        SELECT count(*) FROM verses
        WHERE data_status = 'verified' AND (source_status != 'edition_verified' OR translation_status != 'verified_prose')
    """).fetchone()[0]
    assert invalid_rows == 0, f"Found {invalid_rows} rows claiming 'verified' without edition_verified source and verified_prose translation!"

# Test 5: Shukla Yajur Veda Blocked Guard
def test_yajur_veda_blocked_without_verified_dataset(db_conn):
    c = db_conn.cursor()
    
    # 1. Assert zero Shukla Yajur Veda rows exist in scriptures.db
    syv_count = c.execute("SELECT count(*) FROM verses WHERE scripture = 'SHUKLA_YAJUR_VEDA'").fetchone()[0]
    assert syv_count == 0, f"Found unexpected Shukla Yajur Veda records ({syv_count}) in scriptures.db"
    
    # 2. Assert calling ingest_shukla_yajur_veda() without a verified file raises BlockedCorpusError
    with pytest.raises(BlockedCorpusError) as exc_info:
        ingest_shukla_yajur_veda(db_conn, data_path=None)
    assert "Shukla Yajur Veda ingestion is BLOCKED" in str(exc_info.value)
