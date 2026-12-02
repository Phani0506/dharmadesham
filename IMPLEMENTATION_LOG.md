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

---

## Phase 1.5 — Stabilization Summary

**Execution Date:** 2026-11-26  
**Status:** `COMPLETE`

### A. Fixes Implemented
1. **Frontend/Backend Field Alignment (`frontend/src/services/api.js`, `frontend/src/components/chat/StructuredBotMessage.jsx`, `frontend/src/components/chat/VerseContextModal.jsx`):**
   - Centralized normalization in `adaptBackendMessage()` to map backend `key_learnings` → `applicationSteps` (*"How to apply this today:"*), `primary_citation.source_reference` → `citation.reference`, and `evidence_status` / `status` → `groundingStatus`.
   - Unwrapped persisted `metadata` objects from `GET /api/chats/{chat_id}` so reloaded Phase 1 chats retain citations, practical guidance, and grounding badges while legacy messages (`metadata: null`) continue rendering cleanly.
   - Mapped `all_citations` (excluding primary) into `relatedVerses` and added status-specific badge styling (`Supported`, `Limited Evidence`, `Insufficient Evidence`).
2. **Multi-Turn `chat_id` Persistence (`frontend/src/App.jsx`, `frontend/src/services/api.js`):**
   - Preserved `chat_id` returned by `POST /api/chat` in `adaptBackendMessage()` (`chatId`) and immediately synced `currentChatId` + `currentChatIdRef` in `App.jsx` so Turn 2 follow-ups reuse the exact same conversation ID instead of creating duplicate empty chats.
   - Reset `currentChatId` when switching active scripture (`GITA` / `RAMAYANA` / `MAHABHARATA`) to prevent cross-scripture history mixing.
3. **FTS5 BM25 Query Formulation (`backend/retriever.py`):**
   - Preserved baseline benchmark at `backend/eval/benchmark_report_phase1_baseline.json`.
   - Diagnosed root cause of 5.56% sparse Recall@5: `retrieve_sparse()` joined all raw tokens (including English stopwords and punctuation) with `AND`, causing 34/36 queries to return zero results.
   - Implemented `build_fts5_query()` with English stopword & scripture-boilerplate filtering, possessive/punctuation normalization, safe FTS5 quoting/escaping, exact dotted citation reference preservation (`2.47`, `6.10`), quoted phrase extraction, Devanagari/IAST preservation, and explicit `OR`-based BM25 ranking (`ORDER BY score ASC`) under strict `v.scripture = ?` scoping.
4. **Primary Citation Relevance Validation & CWD-Independent `.env` Loading (`backend/rag_service.py`):**
   - Added `primary_verse_id` to `GeminiGroundedOutput` and implemented `validate_and_select_citations()` with deterministic relevance scoring (`_score_citation_relevance`) against query + central claim + explicit answer citations, strict candidate-subset & canonical DB scripture-scope checks, and a minimum relevance gate (`primary_citation = None` if ungrounded).
   - Removed the offline `candidates[0]` citation fallback when Gemini is unavailable (`primary_citation = None`, `status = "limited_evidence"`).
   - Tightened `has_strong_sparse` in Evidence Gate (`fts_rank <= 3 and fts_bm25 < -5.0`) and made `.env` loading CWD-independent (`load_dotenv(BACKEND_DIR / ".env")`).

### B. Retrieval Benchmark (Before vs. After — Preserved 36-Query `eval_benchmark.json`)

#### Overall (All 36 Queries)
| Method | Hit@1 (Before → After) | Recall@5 (Before → After) | Recall@10 (Before → After) | MRR (Before → After) |
|---|---:|---:|---:|---:|
| **Sparse BM25** | 5.56% → **44.44%** | 5.56% → **52.78%** | 5.56% → **52.78%** | 0.0556 → **0.4745** |
| **Dense Only** | 27.78% → 27.78% | 38.89% → 38.89% | 38.89% → 38.89% | 0.3181 → 0.3181 |
| **Hybrid RRF ($k=60$)** | 30.56% → **38.89%** | 41.67% → **47.22%** | 41.67% → **55.56%** | 0.3458 → **0.4361** |

#### Calibration Split (18 Queries) vs. Held-Out Eval Split (18 Queries)
| Method & Split | Hit@1 (Before → After) | Recall@5 (Before → After) | Recall@10 (Before → After) | MRR (Before → After) |
|---|---:|---:|---:|---:|
| Sparse BM25 — **Calibration** | 5.56% → **50.00%** | 5.56% → **61.11%** | 5.56% → **61.11%** | 0.0556 → **0.5417** |
| Sparse BM25 — **Held-Out Eval** | 5.56% → **38.89%** | 5.56% → **44.44%** | 5.56% → **44.44%** | 0.0556 → **0.4074** |
| Dense Only — **Calibration** | 22.22% → 22.22% | 38.89% → 38.89% | 38.89% → 38.89% | 0.2917 → 0.2917 |
| Dense Only — **Held-Out Eval** | 33.33% → 33.33% | 38.89% → 38.89% | 38.89% → 38.89% | 0.3444 → 0.3444 |
| Hybrid RRF — **Calibration** | 27.78% → **38.89%** | 44.44% → **50.00%** | 44.44% → **61.11%** | 0.3472 → **0.4477** |
| Hybrid RRF — **Held-Out Eval** | 33.33% → **38.89%** | 38.89% → **44.44%** | 38.89% → **50.00%** | 0.3444 → **0.4246** |

### C. Test Results
- **Existing Phase 1 Acceptance Tests:** 11 / 11 PASSED
- **New Phase 1.5 Regression Tests (`tests/test_phase15_stabilization.py`):** 5 / 5 PASSED
- **Total Backend Tests Executed:** **16 / 16 PASSED** (`pytest backend/tests/ -v`)
- **Frontend Lint (`npm run lint`):** PASSED (0 errors, 0 warnings)
- **Frontend Production Build (`npm run build`):** PASSED (`vite build` succeeded in 2.79s)
- **Live Integration Tests:** Verified all 10 scenarios (new Gita chat, multi-turn `"Explain that further."` with same `chat_id`, Ramayana-scoped `supported`, Mahabharata-scoped `MBH_01_056_033`, out-of-scope abstention, greeting bypass, legacy chat history, persisted structured history, primary/secondary citations, and grounding badge/key learnings via real FastAPI + Gemini + `adaptBackendMessage()`).

### D. Remaining Limitations
- Visual Chrome DevTools browser rendering could not be automated in this session because Chrome remote debugging is not enabled on the host; frontend adapter normalization, ESLint, and Vite production build were verified directly instead.
- Bhagavad Gita remains `word_gloss_only` (`limited_evidence`) and Mahabharata remains predominantly `sanskrit_only` (73,728 of 73,821) pending Phase 2 verified prose translations.
- Shukla Yajur Veda remains intentionally blocked pending verified provenance.

### E. Final Status
`COMPLETE`

### F. Final API Scripture Scope Safeguard (Pre-Phase 2)
- **Backend Validation (`backend/database.py`, `backend/main.py`):** Added `database.get_chat(chat_id)` and enforced conversation-level scripture scope validation in `POST /api/chat`. Sending a mismatched `text_type` to an existing `chat_id` now returns **HTTP 409 Conflict** before any write, preserving chat history and original `text_type` untouched. Fresh conversations (`chat_id=None`) continue creating chats for any supported scripture.
- **Frontend Graceful Error Handling (`frontend/src/services/api.js`, `frontend/src/App.jsx`):** Parsed backend `detail` and HTTP `status` on non-OK responses so HTTP `409` / `400` errors display a clear toast and roll back the optimistic user bubble instead of showing an offline notice.
- **Regression Tests Added (`backend/tests/test_phase15_stabilization.py`):** 4 new tests covering same-scope acceptance, Gita→Ramayana rejection (409), Ramayana→Mahabharata rejection (409), history & scope immutability, and fresh conversation creation for all 3 scriptures.
- **Total Backend Tests:** **20 / 20 PASSED** (`pytest backend/tests/ -v`). Frontend `npm run lint` (0 errors) and `npm run build` passed.

---

## Phase 2A — Corpus Enhancement Infrastructure (Batches 1–3, Pre-Batch 4 Hold)

**Execution Date:** 2026-11-26  
**Status:** `BATCHES 1-3 COMPLETE (HELD BEFORE BATCH 4 LIVE PROMOTION)`

### 1. Backup & Additive Schema (Batch 1)
- **WAL-Safe Backup:** `_archive_backup/pre_phase2a_20261126_080355/` (`scriptures.db` integrity `ok`, 97,924 verses, plus `backup_manifest.json` with SHA-256 digests of `scriptures.db`, `chats.db`, and `backend/indexes/*.index`).
- **Additive Schema (`backend/corpus_schema.py`):** Added `corpus_provenance_manifests`, `mbh_export_batches`, append-only `alignment_reviews` (with `BEFORE UPDATE` / `BEFORE DELETE` abort triggers), and idempotent `ensure_phase2a_schema()` adding `verses.translation_manifest_id`.
- **Ramayana Read-Only Audit (`backend/scripts/audit_ramayana_provenance.py`):** Recorded `ramayana_local_json_audit_v1` (`verification_status='audit_only'`, `licensing_status='unknown_unverified'`, `redistribution_cleared=0`). Zero `verses` rows modified (`23,402` intact).
- **Shukla Yajur Veda Guard:** `BlockedCorpusError` verified intact (`0` rows).

### 2. Gita Prose & Mahabharata Review Pipelines (Batch 2)
- **Gita Dual-Gate Ingestion (`backend/scripts/ingest_gita_prose.py`):** Implemented Safeguard A (manifest, licensing, SHA-256 gate) and Safeguard B (701/701 structural + Chapter 13.1 offset + duplicate/length/anchor checks) with non-destructive `UPDATE` and independent translation vs. Sanskrit source provenance.
- **Mahabharata Review Export (`backend/scripts/export_mbh_review.py`):** Exported all 93 `unverified_aligned` rows read-only to:
  - `backend/data/reviews/mbh_review_93.csv`
  - `backend/data/reviews/mbh_review_93.manifest.json` (`export_id=mbh_review_20261126T080608Z`)
- **Mahabharata Review Importer (`backend/scripts/apply_mbh_review.py`):** Enforces per-row `candidate_checksum` + manifest validation, mandatory `reviewer`/`reviewed_at`/`source_evidence`, idempotency (`decision_fingerprint`), append-only history, and separation of alignment approval from licensing clearance.

### 3. Evidence Gate, Provenance UI Labels & Benchmark CLI (Batch 3)
- **Evidence Gate (`backend/rag_service.py`):** Capped `local_prose_unverified` at `limited_evidence`; bounded `supported` strictly by `primary_citation` (`verified_prose` + verified/cleared `translation_manifest_id` + score >= `T_high`); preserved calibrated `T_low`/`T_high` thresholds untouched; exposed `translator` and `translation_manifest_id` on `CitationCard`.
- **Frontend Provenance Labels (`frontend/src/services/api.js`, `StructuredBotMessage.jsx`, `VerseContextModal.jsx`):** Added distinct `translationProvenanceLabel` and `sanskritProvenanceLabel` rendering on citation cards and full-context modal.
- **Benchmark Observation Mode (`backend/eval/benchmark_retrieval.py`):** Added `--output` and `--no-recalibrate` CLI flags.

### 4. Verification Results & Batch 4 Inputs Required
- **Backend `pytest dharmadesham/backend/tests/ -v`:** **25 / 25 PASSED in 40.58s** (all 20 original Phase 1/1.5 tests untouched + 5 new Phase 2A tests on isolated SQLite copies).
- **Frontend `npm run lint`:** PASSED (0 errors, 0 warnings).
- **Frontend `npm run build`:** PASSED (`vite build` succeeded in 2.73s).
- **Live `scriptures.db` State:** 100% unchanged (`GITA`: 701 `word_gloss_only`; `RAMAYANA`: 19,828 `local_prose_unverified` + 3,574 `missing`; `MAHABHARATA`: 93 `unverified_aligned` + 73,728 `missing`).
- **Expected Batch 4 Inputs (Pending Human Supply/Review):**
  - Mahabharata human-reviewed CSV & manifest: `backend/data/reviews/mbh_review_93.csv` + `backend/data/reviews/mbh_review_93.manifest.json`
  - Bhagavad Gita verified prose & manifest: `backend/data/gita_prose_verified.json` + `backend/data/gita_prose_manifest.json`
