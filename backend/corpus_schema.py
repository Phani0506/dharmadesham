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

CREATE TABLE IF NOT EXISTS corpus_provenance_manifests (
    manifest_id TEXT PRIMARY KEY,
    scripture TEXT NOT NULL,
    scope_target TEXT NOT NULL
        CHECK (scope_target IN ('sanskrit_source', 'english_translation', 'combined')),
    verification_status TEXT NOT NULL
        CHECK (verification_status IN ('audit_only', 'unverified', 'pending_review', 'verified', 'rejected')),
    licensing_status TEXT NOT NULL
        CHECK (licensing_status IN (
            'unknown_unverified',
            'pending_clearance',
            'cleared_public_domain',
            'cleared_permissive_license',
            'restricted_blocked'
        )),
    redistribution_cleared INTEGER NOT NULL DEFAULT 0
        CHECK (redistribution_cleared IN (0, 1)),
    edition_title TEXT DEFAULT NULL,
    translator_or_editor TEXT DEFAULT NULL,
    publisher TEXT DEFAULT NULL,
    publication_year INTEGER DEFAULT NULL,
    source_url_or_scan TEXT DEFAULT NULL,
    copyright_jurisdiction_notes TEXT NOT NULL DEFAULT '',
    input_file_path TEXT DEFAULT NULL,
    input_file_sha256 TEXT NOT NULL,
    recorded_by TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    verified_by TEXT DEFAULT NULL,
    verified_at TEXT DEFAULT NULL,
    audit_notes TEXT DEFAULT '',
    CHECK (
        (redistribution_cleared = 1 AND licensing_status IN ('cleared_public_domain', 'cleared_permissive_license'))
        OR (redistribution_cleared = 0 AND licensing_status NOT IN ('cleared_public_domain', 'cleared_permissive_license'))
    ),
    CHECK (
        (verification_status = 'verified'
            AND redistribution_cleared = 1
            AND length(trim(coalesce(edition_title, ''))) > 0
            AND length(trim(coalesce(translator_or_editor, ''))) > 0
            AND length(trim(coalesce(source_url_or_scan, ''))) > 0
            AND length(trim(coalesce(verified_by, ''))) > 0
            AND length(trim(coalesce(verified_at, ''))) > 0)
        OR (verification_status != 'verified'
            AND verified_by IS NULL
            AND verified_at IS NULL)
    )
);

CREATE TABLE IF NOT EXISTS mbh_export_batches (
    export_id TEXT PRIMARY KEY,
    exported_at TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    export_batch_sha256 TEXT NOT NULL,
    manifest_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alignment_reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    verse_id TEXT NOT NULL REFERENCES verses(id),
    export_id TEXT NOT NULL REFERENCES mbh_export_batches(export_id),
    candidate_checksum TEXT NOT NULL,
    decision_fingerprint TEXT NOT NULL UNIQUE,
    previous_translation_status TEXT NOT NULL,
    review_status TEXT NOT NULL
        CHECK (review_status IN ('unverified_aligned', 'approved', 'rejected')),
    source_verified INTEGER NOT NULL DEFAULT 0
        CHECK (source_verified IN (0, 1)),
    translation_manifest_id TEXT DEFAULT NULL REFERENCES corpus_provenance_manifests(manifest_id),
    promoted_to_verified_prose INTEGER NOT NULL DEFAULT 0
        CHECK (promoted_to_verified_prose IN (0, 1)),
    supersedes_review_id INTEGER DEFAULT NULL REFERENCES alignment_reviews(review_id),
    reviewer TEXT NOT NULL,
    reviewed_at TEXT NOT NULL,
    source_evidence TEXT NOT NULL,
    notes TEXT DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_alignment_reviews_verse
    ON alignment_reviews(verse_id, review_id DESC);

CREATE TRIGGER IF NOT EXISTS alignment_reviews_no_update
BEFORE UPDATE ON alignment_reviews
BEGIN
    SELECT RAISE(ABORT, 'alignment_reviews is append-only');
END;

CREATE TRIGGER IF NOT EXISTS alignment_reviews_no_delete
BEFORE DELETE ON alignment_reviews
BEGIN
    SELECT RAISE(ABORT, 'alignment_reviews is append-only');
END;

CREATE TABLE IF NOT EXISTS commentaries (
    id TEXT PRIMARY KEY,
    scripture TEXT NOT NULL,
    chapter_or_sarga INTEGER NOT NULL DEFAULT 0,
    verse_id TEXT DEFAULT NULL REFERENCES verses(id),
    covered_verse_ids TEXT DEFAULT '[]',
    granularity TEXT NOT NULL
        CHECK (granularity IN ('work_intro', 'discourse_intro', 'verse', 'verse_span', 'footnote')),
    content_type TEXT NOT NULL
        CHECK (content_type IN (
            'shankara_bhashyam_translation',
            'bhashyam_translation',
            'bhashyam_sanskrit',
            'sub_commentary_translation',
            'editorial_note',
            'guru_teaching'
        )),
    tradition_or_school TEXT DEFAULT 'Advaita Vedanta',
    original_author TEXT NOT NULL,
    work_title TEXT NOT NULL,
    translator TEXT DEFAULT '',
    language TEXT NOT NULL DEFAULT 'en',
    text TEXT NOT NULL,
    text_norm TEXT NOT NULL DEFAULT '',
    edition_reference TEXT NOT NULL,
    page_start INTEGER DEFAULT NULL,
    page_end INTEGER DEFAULT NULL,
    sequence_order INTEGER NOT NULL,
    manifest_id TEXT NOT NULL REFERENCES corpus_provenance_manifests(manifest_id),
    source_status TEXT NOT NULL DEFAULT 'local_present_unverified'
        CHECK (source_status IN ('edition_verified', 'local_present_unverified', 'unverified')),
    translation_status TEXT NOT NULL DEFAULT 'unverified_aligned'
        CHECK (translation_status IN ('verified_prose', 'local_prose_unverified', 'unverified_aligned', 'sanskrit_original')),
    data_status TEXT NOT NULL DEFAULT 'unverified'
        CHECK (data_status IN ('verified', 'unverified')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_commentaries_verse
    ON commentaries(verse_id, content_type, sequence_order);

CREATE INDEX IF NOT EXISTS idx_commentaries_scope
    ON commentaries(scripture, chapter_or_sarga, content_type);

CREATE VIRTUAL TABLE IF NOT EXISTS commentaries_fts USING fts5(
    id UNINDEXED,
    scripture UNINDEXED,
    verse_id UNINDEXED,
    content_type UNINDEXED,
    original_author,
    work_title,
    edition_reference,
    text,
    text_norm,
    content='commentaries',
    content_rowid='rowid',
    tokenize="unicode61 remove_diacritics 0 categories 'L* N* M* Co'"
);

CREATE TRIGGER IF NOT EXISTS commentaries_ai AFTER INSERT ON commentaries BEGIN
    INSERT INTO commentaries_fts(
        rowid, id, scripture, verse_id, content_type,
        original_author, work_title, edition_reference, text, text_norm
    ) VALUES (
        new.rowid, new.id, new.scripture, new.verse_id, new.content_type,
        new.original_author, new.work_title, new.edition_reference, new.text, new.text_norm
    );
END;

CREATE TRIGGER IF NOT EXISTS commentaries_ad AFTER DELETE ON commentaries BEGIN
    INSERT INTO commentaries_fts(
        commentaries_fts, rowid, id, scripture, verse_id, content_type,
        original_author, work_title, edition_reference, text, text_norm
    ) VALUES (
        'delete', old.rowid, old.id, old.scripture, old.verse_id, old.content_type,
        old.original_author, old.work_title, old.edition_reference, old.text, old.text_norm
    );
END;

CREATE TRIGGER IF NOT EXISTS commentaries_au AFTER UPDATE ON commentaries BEGIN
    INSERT INTO commentaries_fts(
        commentaries_fts, rowid, id, scripture, verse_id, content_type,
        original_author, work_title, edition_reference, text, text_norm
    ) VALUES (
        'delete', old.rowid, old.id, old.scripture, old.verse_id, old.content_type,
        old.original_author, old.work_title, old.edition_reference, old.text, old.text_norm
    );
    INSERT INTO commentaries_fts(
        rowid, id, scripture, verse_id, content_type,
        original_author, work_title, edition_reference, text, text_norm
    ) VALUES (
        new.rowid, new.id, new.scripture, new.verse_id, new.content_type,
        new.original_author, new.work_title, new.edition_reference, new.text, new.text_norm
    );
END;
"""

def ensure_phase2a_schema(conn: sqlite3.Connection) -> None:
    """
    Idempotently applies Phase 2A additive provenance/review tables, triggers,
    and nullable verses.translation_manifest_id column without touching existing rows.
    """
    conn.executescript(SCHEMA_SQL)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(verses)").fetchall()}
    if "translation_manifest_id" not in cols:
        conn.execute(
            "ALTER TABLE verses ADD COLUMN translation_manifest_id TEXT DEFAULT NULL "
            "REFERENCES corpus_provenance_manifests(manifest_id)"
        )
    conn.commit()

def init_scriptures_db(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Initializes scriptures.db with canonical verses table, FTS5 virtual table, and triggers."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase2a_schema(conn)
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
    translation_manifest_id: Optional[str] = None

class ProvenanceManifest(BaseModel):
    manifest_id: str
    scripture: str
    scope_target: Literal["sanskrit_source", "english_translation", "combined"]
    verification_status: Literal["audit_only", "unverified", "pending_review", "verified", "rejected"]
    licensing_status: Literal[
        "unknown_unverified",
        "pending_clearance",
        "cleared_public_domain",
        "cleared_permissive_license",
        "restricted_blocked",
    ]
    redistribution_cleared: bool = False
    edition_title: Optional[str] = None
    translator_or_editor: Optional[str] = None
    publisher: Optional[str] = None
    publication_year: Optional[int] = None
    source_url_or_scan: Optional[str] = None
    copyright_jurisdiction_notes: str = ""
    input_file_path: Optional[str] = None
    input_file_sha256: str
    recorded_by: str
    recorded_at: str
    verified_by: Optional[str] = None
    verified_at: Optional[str] = None
    audit_notes: str = ""

class AlignmentReviewRecord(BaseModel):
    verse_id: str
    export_id: str
    candidate_checksum: str
    decision_fingerprint: str
    previous_translation_status: str
    review_status: Literal["unverified_aligned", "approved", "rejected"]
    source_verified: bool = False
    translation_manifest_id: Optional[str] = None
    promoted_to_verified_prose: bool = False
    supersedes_review_id: Optional[int] = None
    reviewer: str
    reviewed_at: str
    source_evidence: str
    notes: str = ""

class CommentaryRecord(BaseModel):
    id: str
    scripture: str
    chapter_or_sarga: int = 0
    verse_id: Optional[str] = None
    covered_verse_ids: str = "[]"
    granularity: Literal["work_intro", "discourse_intro", "verse", "verse_span", "footnote"]
    content_type: Literal[
        "shankara_bhashyam_translation",
        "bhashyam_translation",
        "bhashyam_sanskrit",
        "sub_commentary_translation",
        "editorial_note",
        "guru_teaching",
    ]
    tradition_or_school: str = "Advaita Vedanta"
    original_author: str
    work_title: str
    translator: str = ""
    language: str = "en"
    text: str
    text_norm: str = ""
    edition_reference: str
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    sequence_order: int
    manifest_id: str
    source_status: Literal["edition_verified", "local_present_unverified", "unverified"] = "local_present_unverified"
    translation_status: Literal["verified_prose", "local_prose_unverified", "unverified_aligned", "sanskrit_original"] = "unverified_aligned"
    data_status: Literal["verified", "unverified"] = "unverified"

