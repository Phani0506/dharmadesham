"""
Canonical Data Ingestion Pipeline for Dharmadesham.
Ingests Bhagavad Gita, Valmiki Ramayana, and Mahabharata into scriptures.db
with exact provenance, FTS5 sync, and Gate 1/2 alignment filters.
"""

import os
import sys
import json
import sqlite3
import logging
from typing import Optional
from pathlib import Path
from collections import Counter
from rapidfuzz import fuzz

from corpus_schema import (
    DEFAULT_DB_PATH,
    init_scriptures_db,
    normalize_devanagari,
    to_ascii_iast
)

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
LOGS_DIR = BACKEND_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOGS_DIR / "ingestion.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("ingest_corpus")

class BlockedCorpusError(Exception):
    """Raised when ingestion is blocked due to missing verified source provenance."""
    pass

def ingest_gita(conn: sqlite3.Connection, gita_path: Path) -> int:
    """
    Ingests Bhagavad Gita from gita.json (701 records).
    Preserves word_meanings separately from prose translation.
    Sets source_status='local_present_unverified', translation_status='word_gloss_only', data_status='unverified'.
    """
    logger.info(f"Ingesting Bhagavad Gita from {gita_path}...")
    with open(gita_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    assert len(data) == 701, f"Expected 701 Gita verses, found {len(data)}"
    
    c = conn.cursor()
    inserted = 0
    for verse in data:
        ch = verse["chapter_number"]
        v_num = verse["verse_number"]
        seq = verse.get("verse_order", v_num)
        sanskrit = verse.get("text", "").strip()
        transliteration = verse.get("transliteration", "").strip()
        word_meanings = verse.get("word_meanings", "").strip()
        
        verse_id = f"GITA_{ch:02d}_{v_num:03d}"
        sanskrit_norm = normalize_devanagari(sanskrit)
        translit_ascii = to_ascii_iast(transliteration)
        source_ref = f"Bhagavad Gita {ch}.{v_num}"
        
        c.execute("""
            INSERT OR REPLACE INTO verses (
                id, scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num, sequence_order,
                sanskrit, sanskrit_norm, transliteration, transliteration_ascii, padachheda, word_meaning,
                translation, commentary, language, source_id, source_reference, translator,
                source_status, translation_status, data_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            verse_id, "GITA", "local_gita_json", str(ch), ch, str(v_num), seq,
            sanskrit, sanskrit_norm, transliteration, translit_ascii, None, word_meanings,
            "", None, "sa", "gita_json_v1", source_ref, "",
            "local_present_unverified", "word_gloss_only", "unverified"
        ))
        inserted += 1
        
    conn.commit()
    logger.info(f"Successfully ingested {inserted} Bhagavad Gita verses.")
    return inserted

def ingest_ramayana(conn: sqlite3.Connection, ramayana_path: Path) -> tuple[int, set[str]]:
    """
    Ingests Valmiki Ramayana from ramayana.json (23,402 records).
    Preserves comments and explanation in commentary.
    Returns (inserted_count, ramayana_sanskrit_norm_set) for Gate 1 exclusion.
    """
    logger.info(f"Ingesting Valmiki Ramayana from {ramayana_path}...")
    with open(ramayana_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    assert len(data) == 23402, f"Expected 23,402 Ramayana verses, found {len(data)}"
    
    kanda_order = {
        "Bala Kanda": ("01", 1),
        "Ayodhya Kanda": ("02", 2),
        "Aranya Kanda": ("03", 3),
        "Kishkindha Kanda": ("04", 4),
        "Sundara Kanda": ("05", 5),
        "Yuddha Kanda": ("06", 6),
        "Uttara Kanda": ("07", 7)
    }
    
    c = conn.cursor()
    inserted = 0
    ramayana_sn_set = set()
    
    for idx, verse in enumerate(data, start=1):
        kanda_name = verse.get("kanda", "").strip()
        k_code, k_num = kanda_order.get(kanda_name, ("99", 99))
        sarga = int(verse.get("sarga", 1))
        shloka_raw = verse.get("shloka", "")
        shloka_str = str(shloka_raw).strip()
        
        # Parse numeric shloka or sequence
        try:
            shloka_int = int(shloka_str)
            shloka_id_str = f"{shloka_int:03d}"
        except ValueError:
            shloka_id_str = shloka_str.replace(" ", "_")
            
        verse_id = f"RAM_{k_code}_{sarga:03d}_{shloka_id_str}"
        sanskrit = (verse.get("shloka_text") or "").strip()
        translit = (verse.get("transliteration") or "").strip()
        translation = (verse.get("translation") or "").strip()
        explanation = (verse.get("explanation") or "").strip()
        comments = verse.get("comments")
        
        sanskrit_norm = normalize_devanagari(sanskrit)
        translit_ascii = to_ascii_iast(translit)
        source_ref = f"Ramayana, {kanda_name} Sarga {sarga}, Shloka {shloka_str}"
        
        # Gate 1 tracking
        if sanskrit_norm:
            ramayana_sn_set.add(sanskrit_norm)
            
        commentary = None
        if explanation or comments:
            commentary = json.dumps({"explanation": explanation, "comments": comments}, ensure_ascii=False)
            
        if translation:
            trans_status = "local_prose_unverified"
            d_status = "unverified"
        else:
            trans_status = "missing"
            d_status = "sanskrit_only"
            
        c.execute("""
            INSERT OR REPLACE INTO verses (
                id, scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num, sequence_order,
                sanskrit, sanskrit_norm, transliteration, transliteration_ascii, padachheda, word_meaning,
                translation, commentary, language, source_id, source_reference, translator,
                source_status, translation_status, data_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            verse_id, "RAMAYANA", "local_ramayana_json", kanda_name, sarga, shloka_str, idx,
            sanskrit, sanskrit_norm, translit, translit_ascii, None, "",
            translation, commentary, "sa", "ramayana_json_v1", source_ref, "",
            "local_present_unverified", trans_status, d_status
        ))
        inserted += 1
        
    conn.commit()
    logger.info(f"Successfully ingested {inserted} Valmiki Ramayana verses.")
    return inserted, ramayana_sn_set

def load_itihasa_pairs(itihasa_dir: Path) -> list[tuple[str, str, str, int, str]]:
    """
    Loads all lines from itihasa/{train_full,dev,test}.{sn,en}.csv
    Returns list of (split, row_idx, sn_raw, en_raw, sn_norm).
    """
    splits = ["train_full", "dev", "test"]
    pairs = []
    for split in splits:
        sn_path = itihasa_dir / f"{split}.sn.csv"
        en_path = itihasa_dir / f"{split}.en.csv"
        assert sn_path.exists() and en_path.exists(), f"Missing split files in {itihasa_dir}"
        
        with open(sn_path, "r", encoding="utf-8") as f_sn, open(en_path, "r", encoding="utf-8") as f_en:
            sn_lines = [l.strip() for l in f_sn]
            en_lines = [l.strip() for l in f_en]
            
        assert len(sn_lines) == len(en_lines), f"Split {split} count mismatch: sn={len(sn_lines)} vs en={len(en_lines)}"
        logger.info(f"Itihasa {split}: loaded {len(sn_lines)} line-parallel pairs.")
        
        for idx, (sn, en) in enumerate(zip(sn_lines, en_lines)):
            if sn and en:
                sn_norm = normalize_devanagari(sn)
                pairs.append((split, idx, sn, en, sn_norm))
                
    logger.info(f"Total valid Itihasa pairs loaded: {len(pairs)}")
    return pairs

def ingest_mahabharata(
    conn: sqlite3.Connection,
    mahabharata_dir: Path,
    itihasa_dir: Path,
    ramayana_sn_set: set[str]
) -> dict:
    """
    Ingests Mahabharata from 18 chapter JSON files (73,821 records)
    executing Gate 1 & Gate 2 alignment rules against itihasa CSVs.
    Logs alignment candidates and audit statistics.
    """
    logger.info("Ingesting Mahabharata with Gate 1 & Gate 2 Alignment Protocol...")
    itihasa_pairs = load_itihasa_pairs(itihasa_dir)
    
    # Build normalized Sanskrit index of Itihasa pairs
    sn_to_pairs = {}
    for pair in itihasa_pairs:
        split, row_idx, sn_raw, en_raw, sn_norm = pair
        # Check Gate 1: Ramayana cross-corpus exclusion
        if sn_norm in ramayana_sn_set:
            continue
        sn_to_pairs.setdefault(sn_norm, []).append(pair)
        
    audit_log_path = LOGS_DIR / "alignment_audit.log"
    candidates_jsonl_path = LOGS_DIR / "alignment_candidates.jsonl"
    
    candidates_file = open(candidates_jsonl_path, "w", encoding="utf-8")
    audit_file = open(audit_log_path, "w", encoding="utf-8")
    
    audit_file.write("=== MAHABHARATA ITIHASA ALIGNMENT AUDIT LOG ===\n\n")
    
    stats = {
        "total_records": 0,
        "exact_unique_matched": 0,
        "exact_duplicate_rejected": 0,
        "rejection_filter_failed": 0,
        "cross_epic_excluded": 0,
        "unmatched_sanskrit_only": 0
    }
    
    c = conn.cursor()
    global_seq = 0
    
    # Process books 1 to 18
    for b in range(1, 19):
        book_file = mahabharata_dir / f"chapter {b}.json"
        assert book_file.exists(), f"Mahabharata book file {book_file} missing!"
        
        with open(book_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        logger.info(f"Book {b}: processing {len(data)} verses...")
        
        # Track seen shloka keys within book to generate deterministic IDs
        seen_keys = Counter()
        
        for verse in data:
            global_seq += 1
            stats["total_records"] += 1
            book_num = verse.get("book", b)
            ch_num = verse.get("chapter", 1)
            shloka_raw = verse.get("shloka", 0)
            
            seen_keys[(ch_num, shloka_raw)] += 1
            dup_occurrence = seen_keys[(ch_num, shloka_raw)]
            
            if dup_occurrence == 1:
                verse_id = f"MBH_{book_num:02d}_{ch_num:03d}_{shloka_raw:03d}"
                shloka_str = str(shloka_raw)
            else:
                verse_id = f"MBH_{book_num:02d}_{ch_num:03d}_{shloka_raw:03d}_{dup_occurrence}"
                shloka_str = f"{shloka_raw}_{dup_occurrence}"
                
            sanskrit = (verse.get("text") or "").strip()
            translit = (verse.get("transliteration") or "").strip()
            sanskrit_norm = normalize_devanagari(sanskrit)
            translit_ascii = to_ascii_iast(translit)
            source_ref = f"Mahabharata, Book {book_num} Chapter {ch_num}, Shloka {shloka_str}"
            
            # --- Gate 1: Check Cross-Corpus Exclusion ---
            if sanskrit_norm in ramayana_sn_set:
                stats["cross_epic_excluded"] += 1
                c.execute("""
                    INSERT OR REPLACE INTO verses (
                        id, scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num, sequence_order,
                        sanskrit, sanskrit_norm, transliteration, transliteration_ascii, padachheda, word_meaning,
                        translation, commentary, language, source_id, source_reference, translator,
                        source_status, translation_status, data_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    verse_id, "MAHABHARATA", "local_mbh_json", str(book_num), ch_num, shloka_str, global_seq,
                    sanskrit, sanskrit_norm, translit, translit_ascii, None, "",
                    "", None, "sa", "mbh_json_v1", source_ref, "",
                    "local_present_unverified", "missing", "sanskrit_only"
                ))
                continue
                
            # --- Gate 2: Exact Canonical Match & Rejection Filters ---
            matched_pairs = sn_to_pairs.get(sanskrit_norm, [])
            
            if len(matched_pairs) == 1:
                # Unique exact Sanskrit match
                split, row_idx, sn_raw, en_raw, _ = matched_pairs[0]
                
                # Apply Rejection Filters
                sn_words = len(sanskrit.split())
                en_words = len(en_raw.split())
                length_ratio = en_words / max(sn_words, 1)
                
                # Rejection Filter 1: Minimum English words >= 4
                # Rejection Filter 2: Length ratio between 0.6 and 6.0
                # Rejection Filter 3: Speaker header collision check
                has_header_collision = False
                for speaker in ["संजय उवाच", "धृतराष्ट्र उवाच", "अर्जुन उवाच", "श्रीभगवानुवाच", "वैशम्पायन उवाच"]:
                    if (speaker in sanskrit) != (speaker in sn_raw):
                        has_header_collision = True
                        break
                        
                if en_words >= 4 and (0.6 <= length_ratio <= 6.0) and not has_header_collision:
                    # Passes rejection filters -> Unverified Aligned (not verified_prose)
                    stats["exact_unique_matched"] += 1
                    c.execute("""
                        INSERT OR REPLACE INTO verses (
                            id, scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num, sequence_order,
                            sanskrit, sanskrit_norm, transliteration, transliteration_ascii, padachheda, word_meaning,
                            translation, commentary, language, source_id, source_reference, translator,
                            source_status, translation_status, data_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        verse_id, "MAHABHARATA", "local_mbh_json", str(book_num), ch_num, shloka_str, global_seq,
                        sanskrit, sanskrit_norm, translit, translit_ascii, None, "",
                        en_raw, None, "sa", f"mbh_json+itihasa_{split}_{row_idx}", source_ref, "M.N. Dutt / Itihasa",
                        "local_present_unverified", "unverified_aligned", "unverified"
                    ))
                    continue
                else:
                    stats["rejection_filter_failed"] += 1
                    audit_file.write(f"REJECTED_FILTER [{verse_id}]: words=({sn_words},{en_words}) ratio={length_ratio:.2f} collision={has_header_collision}\n")
                    audit_file.write(f"  SN: {sanskrit}\n  EN: {en_raw}\n\n")
            elif len(matched_pairs) > 1:
                stats["exact_duplicate_rejected"] += 1
                candidates_file.write(json.dumps({
                    "verse_id": verse_id,
                    "reason": "duplicate_exact_sanskrit_in_itihasa",
                    "count": len(matched_pairs),
                    "candidates": [{"split": p[0], "row": p[1], "en": p[3]} for p in matched_pairs]
                }, ensure_ascii=False) + "\n")
                audit_file.write(f"DUPLICATE_REJECTED [{verse_id}]: {len(matched_pairs)} matches in Itihasa\n\n")
            else:
                stats["unmatched_sanskrit_only"] += 1
                
            # Default fallback for unmatched, duplicate, or filter-rejected: Sanskrit-only
            c.execute("""
                INSERT OR REPLACE INTO verses (
                    id, scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num, sequence_order,
                    sanskrit, sanskrit_norm, transliteration, transliteration_ascii, padachheda, word_meaning,
                    translation, commentary, language, source_id, source_reference, translator,
                    source_status, translation_status, data_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                verse_id, "MAHABHARATA", "local_mbh_json", str(book_num), ch_num, shloka_str, global_seq,
                sanskrit, sanskrit_norm, translit, translit_ascii, None, "",
                "", None, "sa", "mbh_json_v1", source_ref, "",
                "local_present_unverified", "missing", "sanskrit_only"
            ))
            
    conn.commit()
    candidates_file.close()
    audit_file.close()
    
    logger.info("Mahabharata Ingestion Complete. Final Statistics:")
    for k, v in stats.items():
        logger.info(f"  {k:30s}: {v}")
        
    return stats

def ingest_shukla_yajur_veda(conn: sqlite3.Connection, data_path: Optional[Path] = None):
    """
    Guards Shukla Yajur Veda ingestion.
    Treats ingestion as BLOCKED until a verified dataset with documented provenance is supplied.
    """
    if data_path is None or not data_path.exists():
        raise BlockedCorpusError(
            "Shukla Yajur Veda ingestion is BLOCKED. "
            "No verified dataset with confirmed recension, edition, and translator provenance is currently supplied. "
            "Zero synthetic or unverified Vedic records will be fabricated."
        )
    # Future ingestion logic will execute once verified dataset is placed at data_path

def run_full_ingestion(db_path: Path = DEFAULT_DB_PATH):
    """Executes full idempotent corpus ingestion across all scriptures."""
    logger.info(f"Connecting to {db_path}...")
    conn = init_scriptures_db(db_path)
    
    gita_path = REPO_ROOT / "gita.json"
    ramayana_path = REPO_ROOT / "ramayana.json"
    mahabharata_dir = REPO_ROOT / "mahabharata"
    itihasa_dir = REPO_ROOT / "itihasa"
    
    assert gita_path.exists(), f"gita.json not found at {gita_path}"
    assert ramayana_path.exists(), f"ramayana.json not found at {ramayana_path}"
    assert mahabharata_dir.exists(), f"mahabharata/ not found at {mahabharata_dir}"
    assert itihasa_dir.exists(), f"itihasa/ not found at {itihasa_dir}"
    
    # 1. Ingest Gita
    gita_count = ingest_gita(conn, gita_path)
    
    # 2. Ingest Ramayana
    ramayana_count, ramayana_sn_set = ingest_ramayana(conn, ramayana_path)
    
    # 3. Ingest Mahabharata
    mbh_stats = ingest_mahabharata(conn, mahabharata_dir, itihasa_dir, ramayana_sn_set)
    
    # 4. Check BlockedCorpusError on Yajur Veda
    try:
        ingest_shukla_yajur_veda(conn)
    except BlockedCorpusError as e:
        logger.info(f"Verified expected Shukla Yajur Veda blocked guard: {e}")
        
    # Verify Total Counts and FTS5 Sync
    c = conn.cursor()
    total_verses = c.execute("SELECT count(*) FROM verses").fetchone()[0]
    total_fts = c.execute("SELECT count(*) FROM verses_fts").fetchone()[0]
    logger.info(f"Total canonical verses: {total_verses}")
    logger.info(f"Total FTS5 indexed rows: {total_fts}")
    assert total_verses == total_fts, f"FTS5 count mismatch! verses={total_verses} vs fts={total_fts}"
    
    # Run FTS5 integrity check
    integrity = c.execute("INSERT INTO verses_fts(verses_fts) VALUES('integrity-check')").fetchone()
    logger.info("FTS5 table integrity check: PASSED")
    
    conn.close()
    logger.info("Full ingestion pipeline completed successfully.")

if __name__ == "__main__":
    run_full_ingestion()
