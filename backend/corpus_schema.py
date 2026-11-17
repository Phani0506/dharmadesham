"""
Canonical SQLite & FTS5 Database Schema for Dharmadesham Scripture Corpus.
Provides DDL, schema initialization, normalization utilities, and triggers.
"""

import sqlite3
import re
import unicodedata
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Optional, Literal

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BACKEND_DIR / "scriptures.db"

# IAST to ASCII mapping table
IAST_TO_ASCII = {
    'ā': 'a', 'Ā': 'A',
    'ī': 'i', 'Ī': 'I',
    'ū': 'u', 'Ū': 'U',
    'ṛ': 'r', 'Ṛ': 'R',
    'ṝ': 'r', 'Ṝ': 'R',
    'ḷ': 'l', 'Ḷ': 'L',
    'ḹ': 'l', 'Ḹ': 'L',
    'ṅ': 'n', 'Ṅ': 'N',
    'ñ': 'n', 'Ñ': 'N',
    'ṭ': 't', 'Ṭ': 'T',
    'ḍ': 'd', 'Ḍ': 'D',
    'ṇ': 'n', 'Ṇ': 'N',
    'ś': 's', 'Ś': 'S',
    'ṣ': 's', 'Ṣ': 'S',
    'ṃ': 'm', 'Ṃ': 'M',
    'ḥ': 'h', 'Ḥ': 'H',
    'd': 'd', 'D': 'D',
}

def to_ascii_iast(text: str) -> str:
    """Fold IAST transliteration with diacritics into plain ASCII for flexible searching."""
    if not text:
        return ""
    result = []
    for ch in text:
        result.append(IAST_TO_ASCII.get(ch, ch))
    # In case combining accents remain
    norm = "".join(result)
    decomposed = unicodedata.normalize('NFD', norm)
    cleaned = "".join(c for c in decomposed if unicodedata.category(c) != 'Mn')
    return cleaned.lower()

def normalize_devanagari(text: str) -> str:
    """
    Normalizes Devanagari Sanskrit text for search:
    - Normalizes Unicode NFC.
    - Strips dandas (।, ॥), punctuation, and digits.
    - Normalizes Dravidian/Vedic 'ॊ' -> 'ो'.
    - Appends forms with trailing visarga (ः) and anusvara (ं) stripped alongside full tokens.
    """
    if not text:
        return ""
    text = unicodedata.normalize('NFC', text)
    text = text.replace('ॊ', 'ो')
    text = text.replace('ॆ', 'े')
    # Replace dandas and digits with spaces
    text = re.sub(r'[।॥\d\.,;:!\?\(\)\[\]\{\}"\'`\-_\\/]', ' ', text)
    tokens = text.split()
    
    expanded = list(tokens)
    for tok in tokens:
        # If token ends in visarga or anusvara, also append stripped form
        if len(tok) > 1 and tok[-1] in ('ः', 'ं'):
            expanded.append(tok[:-1])
            
    return " ".join(expanded)

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS verses (
    id TEXT PRIMARY KEY,
    scripture TEXT NOT NULL,
    recension_or_edition TEXT NOT NULL,
    book_or_kanda TEXT NOT NULL DEFAULT '',
    chapter_or_sarga INTEGER NOT NULL,
    verse_num TEXT NOT NULL,
    sequence_order INTEGER NOT NULL,
    sanskrit TEXT NOT NULL,
    sanskrit_norm TEXT NOT NULL DEFAULT '',
    transliteration TEXT DEFAULT '',
    transliteration_ascii TEXT DEFAULT '',
    padachheda TEXT DEFAULT NULL,
    word_meaning TEXT DEFAULT '',
    translation TEXT DEFAULT '',
    commentary TEXT DEFAULT NULL,
    language TEXT NOT NULL DEFAULT 'sa',
    source_id TEXT NOT NULL,
    source_reference TEXT NOT NULL,
    translator TEXT DEFAULT '',
    source_status TEXT NOT NULL DEFAULT 'local_present_unverified'
        CHECK (source_status IN ('edition_verified', 'local_present_unverified', 'unverified')),
    translation_status TEXT NOT NULL DEFAULT 'missing'
        CHECK (translation_status IN (
            'verified_prose',
            'local_prose_unverified',
            'word_gloss_only',
            'unverified_aligned',
            'missing'
        )),
    data_status TEXT NOT NULL DEFAULT 'sanskrit_only'
        CHECK (data_status IN (
            'verified',
            'unverified',
            'sanskrit_only'
        )),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num),
    CHECK (
        (data_status = 'verified' AND source_status = 'edition_verified' AND translation_status = 'verified_prose' AND length(trim(translation)) > 0)
        OR (data_status = 'unverified' AND NOT (source_status = 'edition_verified' AND translation_status = 'verified_prose'))
        OR (data_status = 'sanskrit_only' AND translation_status = 'missing' AND trim(translation) = '')
    )
);

CREATE INDEX IF NOT EXISTS idx_verses_scripture_order
    ON verses(scripture, book_or_kanda, chapter_or_sarga, sequence_order);

CREATE INDEX IF NOT EXISTS idx_verses_statuses
    ON verses(scripture, source_status, translation_status, data_status);

CREATE INDEX IF NOT EXISTS idx_verses_source_ref
    ON verses(source_reference);

CREATE VIRTUAL TABLE IF NOT EXISTS verses_fts USING fts5(
    id UNINDEXED,
    scripture UNINDEXED,
    source_reference,
    sanskrit,
    sanskrit_norm,
    transliteration,
    transliteration_ascii,
    word_meaning,
    translation,
    content='verses',
    content_rowid='rowid',
    tokenize="unicode61 remove_diacritics 0 categories 'L* N* M* Co'"
);

CREATE TRIGGER IF NOT EXISTS verses_ai AFTER INSERT ON verses BEGIN
    INSERT INTO verses_fts(
        rowid, id, scripture, source_reference,
        sanskrit, sanskrit_norm, transliteration, transliteration_ascii,
        word_meaning, translation
    ) VALUES (
        new.rowid, new.id, new.scripture, new.source_reference,
        new.sanskrit, new.sanskrit_norm, new.transliteration, new.transliteration_ascii,
        new.word_meaning, new.translation
    );
END;

CREATE TRIGGER IF NOT EXISTS verses_ad AFTER DELETE ON verses BEGIN
    INSERT INTO verses_fts(
        verses_fts, rowid, id, scripture, source_reference,
        sanskrit, sanskrit_norm, transliteration, transliteration_ascii,
        word_meaning, translation
    ) VALUES (
        'delete', old.rowid, old.id, old.scripture, old.source_reference,
        old.sanskrit, old.sanskrit_norm, old.transliteration, old.transliteration_ascii,
        old.word_meaning, old.translation
    );
END;

CREATE TRIGGER IF NOT EXISTS verses_au AFTER UPDATE ON verses BEGIN
    INSERT INTO verses_fts(
        verses_fts, rowid, id, scripture, source_reference,
        sanskrit, sanskrit_norm, transliteration, transliteration_ascii,
        word_meaning, translation
    ) VALUES (
        'delete', old.rowid, old.id, old.scripture, old.source_reference,
        old.sanskrit, old.sanskrit_norm, old.transliteration, old.transliteration_ascii,
        old.word_meaning, old.translation
    );
    INSERT INTO verses_fts(
        rowid, id, scripture, source_reference,
        sanskrit, sanskrit_norm, transliteration, transliteration_ascii,
        word_meaning, translation
    ) VALUES (
        new.rowid, new.id, new.scripture, new.source_reference,
        new.sanskrit, new.sanskrit_norm, new.transliteration, new.transliteration_ascii,
        new.word_meaning, new.translation
    );
END;
"""

def init_scriptures_db(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Initializes scriptures.db with canonical verses table, FTS5 virtual table, and triggers."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    return conn

class VerseRecord(BaseModel):
    id: str
    scripture: str
    recension_or_edition: str
    book_or_kanda: str = ""
    chapter_or_sarga: int
    verse_num: str
    sequence_order: int
    sanskrit: str
    sanskrit_norm: str = ""
    transliteration: str = ""
    transliteration_ascii: str = ""
    padachheda: Optional[str] = None
    word_meaning: str = ""
    translation: str = ""
    commentary: Optional[str] = None
    language: str = "sa"
    source_id: str
    source_reference: str
    translator: str = ""
    source_status: Literal["edition_verified", "local_present_unverified", "unverified"] = "local_present_unverified"
    translation_status: Literal["verified_prose", "local_prose_unverified", "word_gloss_only", "unverified_aligned", "missing"] = "missing"
    data_status: Literal["verified", "unverified", "sanskrit_only"] = "sanskrit_only"

