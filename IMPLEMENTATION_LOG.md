# Dharmadesham — Phase 1 Implementation Log

This log tracks sequential execution, exact commands, outputs, verification test results, and checkpoints for Phase 1.

---

## Batch 1 — Step 1.0: Complete WAL-Safe Backup, Repository Hygiene & Dependency Pinning

**Execution Date:** 2026-11-17  
**Status:** PASSED (All Batch 1 Completion Gates Satisfied)

### 1. Actions Executed
- **Backup Directory Created:** `_archive_backup/pre_phase1_20261117_191021/`
- **.gitignore Updated:** Appended `_archive_backup/` to root `.gitignore` without altering existing rules.
- **Git State Captured:**
  - `git_status.txt` (full porcelain status)
  - `unstaged.patch` (binary diff of working tree)
  - `staged.patch` (binary diff of staged index)
  - `untracked_snapshot/` (copied all 20 untracked files including public images)
- **WAL-Safe SQLite Backup of `chats.db`:**
  - Executed `src_conn.backup(dst_conn)` to `_archive_backup/pre_phase1_20261117_191021/backend_snapshot/chats.db`.
  - Integrity check returned: `ok`.
  - Verified contents: 57 chats, 139 messages across tables `chats`, `messages`, `sqlite_sequence`.
- **Workspace-Wide Orphan Reference Scan:**
  - Scanned 70 text/code files across the repository.
  - Generated `orphan_reference_scan.txt`.
  - Safely moved confirmed unreferenced orphan files to `orphaned_files/`:
    - `mahabharata.index` (root partial 11MB file)
    - `mahabharata_meta.pkl` (root partial 2.8MB file)
    - `itihasa_hf` (duplicate folder)
    - `search_itihasa.py` (root)
    - `backend/search_itihasa.py` (duplicate)
    - `backend/list_models.py` (deprecated SDK)
    - `backend/add_transliteration.py` (hardcoded path utility)
- **Dependency Pinning (`backend/requirements.txt`):**
  - Updated with pinned versions: `fastapi==0.131.0`, `uvicorn==0.41.0`, `google-genai==1.64.0`, `faiss-cpu==1.14.2`, `numpy==2.4.6`, `python-dotenv==1.2.1`, `pydantic==2.13.4`, `sentence-transformers==5.2.3`, `torch==2.12.0+cpu`, `transformers==5.2.0`, `indic-transliteration==2.3.82`, `rapidfuzz==3.12.2`, `httpx==0.28.1`, `pytest==8.3.5`.
  - Installed missing `rapidfuzz`, `pytest`, `httpx` in `backend/venv`.
  - Verified clean import test of all core packages.
- **Path Portability & Port Standardization:**
  - `database.py` updated to resolve `DB_FILE = Path(__file__).resolve().parent / "chats.db"`.
  - Standardized backend port to `8005` in `README.md` and `backend/main.py` entrypoint.
- **Acceptance Test 11 (`tests/test_backup_wal_safety_and_reference_scan.py`):**
  - Ran `pytest -v tests/test_backup_wal_safety_and_reference_scan.py` -> **PASSED (1/1)**.

---

## Batch 2 — Step 1.1: Canonical scriptures.db, FTS5 & Validated Ingestion

**Execution Date:** 2026-11-17  
**Status:** PASSED (All Batch 2 Completion Gates Satisfied)

### 1. Actions Executed
- **Database Schema Created (`corpus_schema.py`):**
  - Canonical `verses` table with composite `UNIQUE(scripture, recension_or_edition, book_or_kanda, chapter_or_sarga, verse_num)`.
  - Orthogonal status columns: `source_status` (`edition_verified`, `local_present_unverified`, `unverified`), `translation_status` (`verified_prose`, `local_prose_unverified`, `word_gloss_only`, `unverified_aligned`, `missing`), and `data_status` (`verified`, `unverified`, `sanskrit_only`) with strict SQLite check constraints.
  - External-content `verses_fts` virtual table using `id UNINDEXED`, `content='verses'`, `content_rowid='rowid'`, and `tokenize="unicode61 remove_diacritics 0 categories 'L* N* M* Co'"`.
  - Automatic synchronization triggers: `verses_ai`, `verses_ad`, `verses_au`.
  - Sanskrit Devanagari normalizer (`normalize_devanagari`) and IAST-to-ASCII folder (`to_ascii_iast`).
- **Corpus Ingestion Executed (`ingest_corpus.py`):**
  - **Bhagavad Gita:** 701 records ingested from `gita.json`. Preserved `word_meanings` in `word_meaning`; `translation = ""`; marked `translation_status = 'word_gloss_only'`, `data_status = 'unverified'`.
  - **Valmiki Ramayana:** 23,402 records ingested from `ramayana.json`. Preserved `comments` and `explanation` in JSON `commentary`; 19,828 records marked `local_prose_unverified`, 3,574 marked `missing`.
  - **Mahabharata:** 73,821 records ingested from 18 books. Applied Gate 1 cross-epic Ramayana exclusion and Gate 2 multi-gate rejection filters (word count, length ratio, speaker collision check). Resulted in:
    - 93 unique exact matches passing rejection filters -> `translation_status = 'unverified_aligned'`, `data_status = 'unverified'`.
    - 73,728 records stored as `sanskrit_only` (`translation_status = 'missing'`).
    - 0 records marked `verified_prose` or `data_status = 'verified'`.
    - Generated `logs/alignment_audit.log` and `logs/alignment_candidates.jsonl`.
  - **Shukla Yajur Veda:** Verified `BlockedCorpusError` guard; 0 fabricated records.
- **Database Totals & Integrity:**
  - Total canonical records in `verses`: **97,924**
  - Total indexed rows in `verses_fts`: **97,924**
  - FTS5 table integrity check: `ok`.
- **Acceptance Tests 1–5 (`tests/test_corpus_integrity.py`):**
  - `test_fts5_external_content_and_triggers` -> **PASSED**
  - `test_fts5_sanskrit_and_iast_tokenization` -> **PASSED**
  - `test_mahabharata_alignment_rejects_ambiguous_and_fuzzy` -> **PASSED**
  - `test_source_and_translation_status_semantics` -> **PASSED**
  - `test_yajur_veda_blocked_without_verified_dataset` -> **PASSED**
  - Combined suite (`tests/test_backup_wal_safety_and_reference_scan.py` + `tests/test_corpus_integrity.py`): **6 passed in 2.71s**.

---

## Batch 3 — Step 1.2: Scoped Hybrid Retrieval & Benchmark Evaluation

**Execution Date:** 2026-11-17  
**Status:** PASSED (All Batch 3 Completion Gates Satisfied)

### 1. Actions Executed
- **FAISS Dense Indexes Built (`retriever.py` & `build_dense_indexes.py`):**
  - Model: `all-MiniLM-L6-v2` (dimension 384) with `IndexFlatIP` and L2 normalization ($cosine = \langle u, v \rangle$).
  - `gita_dense.index`: 701 vectors (1.03 MB), built in 36.30s.
  - `ramayana_dense.index`: 23,402 vectors (34.28 MB), built in 516.50s.
  - `mahabharata_dense.index`: 73,821 vectors (108.14 MB), built in 965.97s.
- **Ground Truth Benchmark Created (`eval/eval_benchmark.json`):**
  - Curated 36 ground truth queries (12 english_conceptual, 12 sanskrit_iast_keyword, 12 narrative_lookup).
  - 12 Gita queries, 12 Ramayana queries, 12 Mahabharata queries.
  - Strict 50/50 split: 18 calibration queries and 18 held-out evaluation queries.
  - 100% of expected verse IDs verified in `scriptures.db`.
- **Rigorous Comparative Benchmark (`eval/benchmark_retrieval.py`):**
  - Evaluated Sparse BM25, Dense Cosine, and Hybrid RRF ($k=60$) across all 36 benchmark queries.
  - Overall Performance Summary:
    - **Hybrid RRF ($k=60$):** Hit@1: `0.3056`, Recall@5: `0.4167`, Recall@10: `0.4167`, MRR: `0.3458`
    - **Dense-only:** Hit@1: `0.2778`, Recall@5: `0.3889`, Recall@10: `0.3889`, MRR: `0.3181`
    - **Sparse-only (BM25):** Hit@1: `0.0556`, Recall@5: `0.0556`, Recall@10: `0.0556`, MRR: `0.0556`
  - Output written to `eval/benchmark_report.json`.
- **Evidence Gate Threshold Calibration:**
  - `english_conceptual`: $T_{\text{high}} = 0.432$, $T_{\text{low}} = 0.294$, $RRF_{\text{high}} = 0.0150$, $RRF_{\text{low}} = 0.0105$
  - `sanskrit_iast_keyword`: $T_{\text{high}} = 0.478$, $T_{\text{low}} = 0.250$, $RRF_{\text{high}} = 0.0150$, $RRF_{\text{low}} = 0.0102$
  - `narrative_lookup`: $T_{\text{high}} = 0.495$, $T_{\text{low}} = 0.407$, $RRF_{\text{high}} = 0.0150$, $RRF_{\text{low}} = 0.0107$

---

## Batch 4 — Steps 1.3 & 1.4: Grounded Multi-Turn RAG Service & FastAPI Integration

**Execution Date:** 2026-11-17  
**Status:** PASSED (All Batch 4 Completion Gates Satisfied)

### 1. Actions Executed
- **Production Grounded RAG Service (`rag_service.py`):**
  - **Greeting Check:** Regex pattern bypass (`hi`, `hello`, `namaste`, `pranam`, etc.) returns standard warm greeting immediately with `status = "supported"`, zero LLM calls.
  - **Context Expansion (Multi-turn):** Evaluates prior turns only when explicit pronouns (`he`, `she`, `it`, `they`, `this`, `that`) or follow-up markers (`why`, `how so`, `explain that`) are present. Standalone queries (even < 6 words) are preserved intact. Resolves deterministically with zero Gemini calls prior to Evidence Gate.
  - **Scoped Hybrid Retrieval:** Executes `retriever.retrieve(query, scripture=text_type, top_k=5)`.
  - **Multi-Dimensional Evidence Gate:**
    - Rejects noise/out-of-scope queries ($dense < T_{\text{low}}$ and no sparse match) with polite abstention and **ZERO Gemini calls**.
    - Strict status cap: `word_gloss_only` is NEVER marked `supported` (capped at `limited_evidence`).
    - Only records with verified/valid continuous prose qualify for `supported`.
  - **Structured Generation (Single Gemini Call):** Invokes Gemini 2.5 Flash with fallback model list (`gemini-2.5-flash-lite`, `gemini-2.0-flash`, `gemini-2.0-flash-lite-001`) with structured output schema `GeminiGroundedOutput`.
  - **Citation Validation & DB Hydration:**
    - Validates `selected_verse_ids ⊆ candidate_ids`.
    - If empty or invalid: **ZERO fallback to `candidates[0]`**. Primary citation set to `None`, status degrades to `limited_evidence`.
    - If valid: hydrates exact `sanskrit`, `transliteration`, `translation`, `source_reference` from `scriptures.db`.
- **Database Schema Upgrade (`database.py`):**
  - Added `metadata_json TEXT DEFAULT NULL` column to `messages` table via safe `ALTER TABLE` in `init_db()`.
  - `add_message` persists grounding metadata JSON.
  - `get_messages` returns `metadata` dict or `None`. Verified 100% backward compatibility on 57 legacy chats and 139 legacy messages.
- **FastAPI Endpoints Upgraded (`main.py`):**
  - Implemented async `lifespan` context manager loading `HybridRetriever` and `RagService` into `app.state` once.
  - Standardized on port `8005`.
  - Updated `/api/chat` returning `GroundedChatResponse` containing `answer: str` for legacy frontend compatibility, plus `primary_citation`, `all_citations`, `key_learnings`, `status`, `evidence_status`, and `retrieved_candidates`.
- **Unit & Integration Tests 6–10 (`tests/test_rag_pipeline.py`):**
  - `test_test6_word_gloss_status_cap` -> **PASSED**
  - `test_test7_insufficient_evidence_zero_gemini_calls` -> **PASSED**
  - `test_test8_anaphora_resolution_standalone_vs_followup` -> **PASSED**
  - `test_test9_citation_validation_no_fallback` -> **PASSED**
  - `test_test10_scripture_scope_and_legacy_chat_history` -> **PASSED**
- **Full Test Suite Execution:**
  - Ran `pytest backend/tests/ -v` -> **ALL 11 TESTS PASSED in 16.50s**.
- **FastAPI Client Integration Check:**
  - Validated `/api/chats`, `/api/chat` (greeting, insufficient evidence, chat history with metadata) using `TestClient` -> All passed (HTTP 200).

---

## Final Phase 1 Test Matrix (11 of 11 Passed)

| Test ID | Test Name | Target Module | Status | Verification Detail |
|---|---|---|---|---|
| **Test 1** | `test_fts5_external_content_and_triggers` | `corpus_schema.py` | **PASSED** | FTS5 rowid correctly maps to `verses.rowid`; INSERT, UPDATE, DELETE sync triggers verified. |
| **Test 2** | `test_fts5_sanskrit_and_iast_tokenization` | `corpus_schema.py` | **PASSED** | Devanagari combining marks (`categories 'L* N* M* Co'`) and ASCII-folded IAST queries verified. |
| **Test 3** | `test_mahabharata_alignment_rejects_ambiguous_and_fuzzy` | `ingest_corpus.py` | **PASSED** | Rejection filters block cross-epic Ramayana collisions and length-distorted fuzzy matches; 0 marked `verified_prose`. |
| **Test 4** | `test_source_and_translation_status_semantics` | `corpus_schema.py` | **PASSED** | Orthogonal source, translation, and data status semantics verified across Gita, Ramayana, and Mahabharata. |
| **Test 5** | `test_yajur_veda_blocked_without_verified_dataset` | `ingest_corpus.py` | **PASSED** | `BlockedCorpusError` raised; exactly 0 Shukla Yajur Veda records fabricated or ingested. |
| **Test 6** | `test_test6_word_gloss_status_cap` | `rag_service.py` | **PASSED** | Gita verses with `word_gloss_only` are strictly capped at `limited_evidence`; never receive `supported`. |
| **Test 7** | `test_test7_insufficient_evidence_zero_gemini_calls` | `rag_service.py` | **PASSED** | Out-of-scope/nonsense query returns polite abstention with exactly 0 Gemini calls (`assert_not_called()`). |
| **Test 8** | `test_test8_anaphora_resolution_standalone_vs_followup` | `rag_service.py` | **PASSED** | Short standalone query preserved unmodified; follow-up query with pronouns expanded deterministically. |
| **Test 9** | `test_test9_citation_validation_no_fallback` | `rag_service.py` | **PASSED** | Invalid/fabricated verse ID from LLM results in `primary_citation = None`; zero fallback to `candidates[0]`. |
| **Test 10** | `test_test10_scripture_scope_and_legacy_chat_history` | `main.py`, `database.py` | **PASSED** | Strict scripture scoping verified; legacy chat records with NULL `metadata_json` load without error. |
| **Test 11** | `test_backup_wal_safety_and_reference_scan` | `_archive_backup/` | **PASSED** | WAL-safe SQLite backup verified (`PRAGMA integrity_check == ok`); orphan reference scan verified complete. |
