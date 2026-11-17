# Dharmadesham — Deep-Dive Technical Architecture Audit

> [!IMPORTANT]
> **Audit Scope & Methodology**: This audit was generated via static and dynamic inspection of every source file, configuration manifest, SQLite database (`chats.db`), serialized pickle metadata store (`*_meta.pkl`), FAISS binary index (`*.index`), and raw scripture corpus across `c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham`. Unimplemented features requested or implied by the UI/architecture are explicitly marked as **`NOT IMPLEMENTED YET`**.

---

### 1. Repository & Directory Tree

#### 1.1 Complete Directory Tree
*(Excludes `node_modules/`, `.git/`, `venv/`, `__pycache__/`, and build artifacts)*

```text
c:/Users/phani/Downloads/Mine/Repos/dharmadesham/
└── dharmadesham/
    ├── .gitignore                              (226 B)
    ├── README.md                               (2,140 B)
    ├── gita.json                               (667,709 B)
    ├── ramayana.json                           (25,325,368 B)
    ├── mahabharata.index                       (11,054,637 B)  [Stale partial index — Chapter 1 only]
    ├── mahabharata_meta.pkl                    (2,796,473 B)   [Stale partial metadata — Chapter 1 only]
    ├── search_itihasa.py                       (203 B)
    │
    ├── backend/
    │   ├── .env                                (56 B)
    │   ├── requirements.txt                    (119 B)
    │   ├── main.py                             (3,208 B)
    │   ├── database.py                         (2,684 B)
    │   ├── chats.db                            (106,496 B)
    │   ├── rag.py                              (4,242 B)
    │   ├── rag_ramayana.py                     (4,057 B)
    │   ├── rag_mahabharata.py                  (5,410 B)
    │   ├── ingest.py                           (2,116 B)
    │   ├── ingest_ramayana.py                  (2,661 B)
    │   ├── ingest_mahabharata.py               (2,792 B)
    │   ├── gita.index                          (1,076,781 B)
    │   ├── gita_meta.pkl                       (510,352 B)
    │   ├── ramayana.index                      (35,945,517 B)
    │   ├── ramayana_meta.pkl                   (20,896,025 B)
    │   ├── mahabharata.index                   (113,389,101 B)
    │   ├── mahabharata_meta.pkl                (28,610,820 B)
    │   ├── add_transliteration.py              (1,285 B)
    │   ├── map_itihasa_translations.py         (2,508 B)
    │   ├── search_itihasa.py                   (230 B)
    │   ├── test_faiss.py                       (1,422 B)
    │   ├── list_models.py                      (348 B)
    │   └── list_models_new.py                  (331 B)
    │
    ├── frontend/
    │   ├── .gitignore                          (253 B)
    │   ├── README.md                           (1,157 B)
    │   ├── package.json                        (636 B)
    │   ├── package-lock.json                   (100,383 B)
    │   ├── vite.config.js                      (305 B)
    │   ├── eslint.config.js                    (758 B)
    │   ├── index.html                          (778 B)
    │   ├── public/
    │   │   ├── 1.jpg                           (522,173 B)
    │   │   ├── 2.jpg                           (143,588 B)
    │   │   ├── 3.jpg                           (439,832 B)
    │   │   ├── bg.jpg                          (472,778 B)
    │   │   └── vite.svg                        (1,497 B)
    │   └── src/
    │       ├── main.jsx                        (229 B)
    │       ├── App.jsx                         (15,884 B)
    │       ├── App.css                         (16,530 B)
    │       ├── index.css                       (329 B)
    │       └── assets/
    │           └── react.svg                   (4,126 B)
    │
    ├── mahabharata/
    │   ├── chapter 1.json                      (3,530,808 B)
    │   ├── chapter 2.json                      (1,161,065 B)
    │   ├── chapter 3.json                      (5,062,268 B)
    │   ├── chapter 4.json                      (897,986 B)
    │   ├── chapter 5.json                      (3,004,925 B)
    │   ├── chapter 6.json                      (2,627,043 B)
    │   ├── chapter 7.json                      (3,938,375 B)
    │   ├── chapter 8.json                      (1,960,392 B)
    │   ├── chapter 9.json                      (1,614,131 B)
    │   ├── chapter 10.json                     (373,898 B)
    │   ├── chapter 11.json                     (348,942 B)
    │   ├── chapter 12.json                     (6,321,719 B)
    │   ├── chapter 13.json                     (3,189,305 B)
    │   ├── chapter 14.json                     (1,335,667 B)
    │   ├── chapter 15.json                     (510,481 B)
    │   ├── chapter 16.json                     (133,618 B)
    │   ├── chapter 17.json                     (51,694 B)
    │   └── chapter 18.json                     (93,154 B)
    │
    ├── itihasa/
    │   ├── .gitattributes                      (1,293 B)
    │   ├── README.md                           (3,110 B)
    │   ├── itihasa.py                          (5,013 B)
    │   ├── dev.en.csv                          (1,133,137 B)
    │   ├── dev.sn.csv                          (1,725,849 B)
    │   ├── test.en.csv                         (2,101,376 B)
    │   ├── test.sn.csv                         (3,210,768 B)
    │   ├── train.en.csv                        (136 B)         [Git LFS pointer]
    │   ├── train.sn.csv                        (136 B)         [Git LFS pointer]
    │   ├── train_full.en.csv                   (13,525,355 B)
    │   └── train_full.sn.csv                   (20,553,827 B)
    │
    └── itihasa_hf/
        ├── .gitattributes                      (1,293 B)
        ├── README.md                           (3,110 B)
        ├── itihasa.py                          (5,013 B)
        ├── dev.en.csv                          (1,133,137 B)
        ├── dev.sn.csv                          (1,725,849 B)
        ├── test.en.csv                         (2,101,376 B)
        ├── test.sn.csv                         (3,210,768 B)
        ├── train.en.csv                        (136 B)         [Git LFS pointer]
        └── train.sn.csv                        (136 B)         [Git LFS pointer]
```

#### 1.2 Top-Level Folder & Core File Responsibilities

| Path | Responsibility |
| :--- | :--- |
| `dharmadesham/` | Project root containing raw Gita/Ramayana JSON datasets, sub-packages (`backend/`, `frontend/`, `mahabharata/`, `itihasa/`, `itihasa_hf/`), and orphaned root-level Mahabharata index files. |
| [README.md](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/README.md) | Setup and local execution guide for the Bhagavad Gita RAG MVP. |
| [gita.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/gita.json) | Raw Bhagavad Gita corpus (701 verses with Sanskrit text, IAST transliteration, and word-by-word meanings). |
| [ramayana.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/ramayana.json) | Raw Valmiki Ramayana corpus (23,402 shlokas across Kandas with Sanskrit text, transliteration, word translation, explanation, and comments). |
| `dharmadesham/mahabharata/` | Raw Mahabharata corpus split across 18 JSON files (`chapter 1.json` to `chapter 18.json`, representing the 18 Parvas/Books, totaling 73,821 shlokas). |
| `dharmadesham/itihasa/` & `itihasa_hf/` | Clones of the HuggingFace `rahular/itihasa` parallel Sanskrit-English dataset (93,030 shloka-translation pairs across `train_full`, `dev`, `test`), used for experimental translation alignment. |
| `dharmadesham/backend/` | Python FastAPI application server, RAG retrieval/generation modules, offline ingestion scripts, SQLite chat history persistence, and production FAISS indices. |
| [main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py) | FastAPI entrypoint defining CORS middleware, Pydantic request/response schemas, and 4 REST endpoints (`/api/chats`, `/api/chats/{chat_id}`, `/api/chat`). |
| [database.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/database.py) | SQLite3 persistence layer managing `chats` and `messages` tables in `backend/chats.db`, including automatic chat title truncation on first user message. |
| [rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py) | Bhagavad Gita RAG pipeline: lazy-loads `all-MiniLM-L6-v2`, `gita.index`, and `gita_meta.pkl`; retrieves `top_k=2` verses; queries Gemini with model fallback. |
| [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py) | Ramayana RAG pipeline: lazy-loads `all-MiniLM-L6-v2`, `ramayana.index`, and `ramayana_meta.pkl`; retrieves `top_k=2` verses; queries Gemini with model fallback. |
| [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py) | Mahabharata RAG pipeline: lazy-loads `all-MiniLM-L6-v2`, `mahabharata.index`, and `mahabharata_meta.pkl`; retrieves `top_k=5` verses; queries Gemini (`temperature=0.3`, `top_p=0.95`) so the LLM dynamically translates the Sanskrit shloka. |
| [ingest.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest.py) | Offline ingestion script that reads `../gita.json`, encodes 701 verses with `all-MiniLM-L6-v2`, and writes `gita.index` and `gita_meta.pkl`. |
| [ingest_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest_ramayana.py) | Offline ingestion script that reads `../ramayana.json`, encodes 23,402 verses with `all-MiniLM-L6-v2`, and writes `ramayana.index` and `ramayana_meta.pkl`. |
| [ingest_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest_mahabharata.py) | Offline ingestion script that globs `../mahabharata/*.json`, encodes 73,821 verses with `all-MiniLM-L6-v2`, and writes `mahabharata.index` and `mahabharata_meta.pkl`. |
| [add_transliteration.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/add_transliteration.py) | One-off utility script that uses `indic_transliteration.sanscript` (`DEVANAGARI` to `IAST`) to inject `"transliteration"` fields into `mahabharata/chapter *.json` in-place. |
| [map_itihasa_translations.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/map_itihasa_translations.py) | Experimental standalone script attempting substring matching of normalized Sanskrit shlokas between `mahabharata/chapter 1.json` (first 20 items) and `itihasa/*.csv`. |
| [test_faiss.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/test_faiss.py) | Diagnostic CLI script testing `mahabharata.index` retrieval for the query `"What happens in the Sauptika Parva?"`. |
| [list_models.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/list_models.py) & [list_models_new.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/list_models_new.py) | Diagnostic scripts that list available Gemini models using the legacy `google.generativeai` SDK and the new `google.genai` SDK respectively. |
| `dharmadesham/frontend/` | React 19 + Vite 7 single-page web application with glassmorphic cosmic UI, category navigation, chat interface, and slide-out chat history drawer. |
| [App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx) | Monolithic React component containing all view states (`LANDING`, `SUBMENU`, `CHAT`), SVG iconography, sidebar drawer, and `fetch` calls to `/api/chats` and `/api/chat`. |
| [App.css](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.css) | Complete styling (804 lines) for cosmic glow animations, floating particles, responsive breakpoints, glassmorphic cards, sidebar drawer, and chat bubbles. |

---

### 2. Tech Stack, Dependencies & Environment

#### 2.1 Backend Python Dependencies
Defined in [requirements.txt](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/requirements.txt) (unpinned in manifest) and resolved inside `backend/venv`:

| Package in `requirements.txt` | Manifest Spec | Installed Version in `backend/venv` | Notes / Transitive Core Packages |
| :--- | :--- | :--- | :--- |
| `fastapi` | unpinned | `0.131.0` | Uses `starlette==0.52.1` |
| `uvicorn` | unpinned | `0.41.0` | ASGI server (`h11==0.16.0`, `websockets==15.0.1`) |
| `google-generativeai` | unpinned | `0.8.6` | Legacy SDK (only used in `list_models.py`) |
| `google-genai` | unpinned | `1.64.0` | Active SDK used in `rag*.py` |
| `faiss-cpu` | unpinned | `1.14.2` | Facebook AI Similarity Search (CPU) |
| `numpy` | unpinned | `2.4.6` | Array manipulation (`float32` casting) |
| `python-dotenv` | unpinned | `1.2.1` | Loads `backend/.env` |
| `pydantic` | unpinned | `2.13.4` | Uses `pydantic_core==2.46.4` |
| `sentence-transformers` | unpinned | `5.2.3` | Uses `transformers==5.2.0`, `torch==2.12.0+cpu`, `tokenizers==0.22.2`, `huggingface_hub==1.4.1`, `scikit-learn==1.8.0`, `scipy==1.17.1` |
| *(Installed dynamically via `add_transliteration.py`)* | N/A | `indic_transliteration==2.3.82` | Used for Devanagari-to-IAST transliteration |

*Note: Neither `pyproject.toml` nor `pubspec.yaml` exists in the workspace.*

#### 2.2 Frontend Node.js Dependencies
Extracted verbatim from [package.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/package.json):

**`dependencies`:**
- `lucide-react`: `^0.575.0`
- `react`: `^19.2.0`
- `react-dom`: `^19.2.0`

**`devDependencies`:**
- `@eslint/js`: `^9.39.1`
- `@types/react`: `^19.2.7`
- `@types/react-dom`: `^19.2.3`
- `@vitejs/plugin-react`: `^5.1.1`
- `eslint`: `^9.39.1`
- `eslint-plugin-react-hooks`: `^7.0.1`
- `eslint-plugin-react-refresh`: `^0.4.24`
- `globals`: `^16.5.0`
- `vite`: `^7.3.1`

#### 2.3 Environment Variables
All environment variable keys referenced across the codebase (values redacted per security policy):

| Variable Name | Source File(s) | Usage | Value in `.env` |
| :--- | :--- | :--- | :--- |
| `GEMINI_API_KEY` | `backend/.env`<br>[rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L11)<br>[rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L11)<br>[rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L11)<br>[list_models.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/list_models.py#L6)<br>[list_models_new.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/list_models_new.py#L6) | Loaded via `dotenv.load_dotenv()` and `os.getenv("GEMINI_API_KEY")` to authenticate `genai.Client(api_key=API_KEY)` | `GEMINI_API_KEY=REDACTED` |

*Note: `.env.example` is **`NOT IMPLEMENTED YET`**. No `process.env` or `import.meta.env` calls exist in the frontend.*

#### 2.4 Runtimes & Web Frameworks
- **Python Runtime**: `Python 3.13.13` (`tags/v3.13.13:01104ce`, 64-bit AMD64) in `backend/venv`.
- **Node.js Runtime**: `v24.16.0` (with `npm 11.13.0`).
- **Backend Web Framework**: **FastAPI** (`0.131.0`) served via **Uvicorn** (`0.41.0`).
- **Frontend Web Framework**: **React** (`^19.2.0`) bundled and served via **Vite** (`^7.3.1`). Mobile frameworks (Flutter / React Native) are **`NOT IMPLEMENTED YET`**.

---

### 3. Data Corpus & Ingestion Pipeline (Ramayana, Mahabharata, Bhagavad Gita, Vedas)

> [!WARNING]
> **Vedas, Puranas, Rishis, Shastras, Bhagavadpadas**: **`NOT IMPLEMENTED YET`**. No raw data files, ingestion scripts, or FAISS indices exist for the Vedas or other non-Smriti categories. In [App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L87-L94), `vedas`, `puranas`, `rishis`, `shastras`, and `bhagavadpadas` are hardcoded with `disabled: true`.

#### 3.1 Inventory of Raw and Processed Data Files

| File Path (Relative to `dharmadesham/`) | Format | Exact Size (Bytes) | Record / Row / Vector Count | Status & Role |
| :--- | :--- | :--- | :--- | :--- |
| [gita.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/gita.json) | JSON | `667,709` | `701` verses | Active raw source for Bhagavad Gita |
| [ramayana.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/ramayana.json) | JSON | `25,325,368` | `23,402` shlokas | Active raw source for Ramayana |
| `mahabharata/chapter 1.json` | JSON | `3,530,808` | `7,197` shlokas | Adi Parva (Book 1) |
| `mahabharata/chapter 2.json` | JSON | `1,161,065` | `2,390` shlokas | Sabha Parva (Book 2) |
| `mahabharata/chapter 3.json` | JSON | `5,062,268` | `10,318` shlokas | Vana Parva (Book 3) |
| `mahabharata/chapter 4.json` | JSON | `897,986` | `1,824` shlokas | Virata Parva (Book 4) |
| `mahabharata/chapter 5.json` | JSON | `3,004,925` | `6,063` shlokas | Udyoga Parva (Book 5) |
| `mahabharata/chapter 6.json` | JSON | `2,627,043` | `5,407` shlokas | Bhishma Parva (Book 6) |
| `mahabharata/chapter 7.json` | JSON | `3,938,375` | `8,152` shlokas | Drona Parva (Book 7) |
| `mahabharata/chapter 8.json` | JSON | `1,960,392` | `3,871` shlokas | Karna Parva (Book 8) |
| `mahabharata/chapter 9.json` | JSON | `1,614,131` | `3,315` shlokas | Shalya Parva (Book 9) |
| `mahabharata/chapter 10.json` | JSON | `373,898` | `772` shlokas | Sauptika Parva (Book 10) |
| `mahabharata/chapter 11.json` | JSON | `348,942` | `730` shlokas | Stri Parva (Book 11) |
| `mahabharata/chapter 12.json` | JSON | `6,321,719` | `12,866` shlokas | Shanti Parva (Book 12) |
| `mahabharata/chapter 13.json` | JSON | `3,189,305` | `6,538` shlokas | Anushasana Parva (Book 13) |
| `mahabharata/chapter 14.json` | JSON | `1,335,667` | `2,743` shlokas | Ashvamedhika Parva (Book 14) |
| `mahabharata/chapter 15.json` | JSON | `510,481` | `1,062` shlokas | Ashramavasika Parva (Book 15) |
| `mahabharata/chapter 16.json` | JSON | `133,618` | `273` shlokas | Mausala Parva (Book 16) |
| `mahabharata/chapter 17.json` | JSON | `51,694` | `106` shlokas | Mahaprasthanika Parva (Book 17) |
| `mahabharata/chapter 18.json` | JSON | `93,154` | `194` shlokas | Svargarohana Parva (Book 18) |
| **Total `mahabharata/*.json`** | **18 JSONs** | **`36,155,471`** | **`73,821` shlokas** | **Active raw source for Mahabharata** |
| `backend/gita.index` | FAISS Index | `1,076,781` | `701` vectors (`d=384`) | Active Gita FAISS index |
| `backend/gita_meta.pkl` | Pickle | `510,352` | `701` dicts | Active Gita metadata store |
| `backend/ramayana.index` | FAISS Index | `35,945,517` | `23,402` vectors (`d=384`) | Active Ramayana FAISS index |
| `backend/ramayana_meta.pkl` | Pickle | `20,896,025` | `23,402` dicts | Active Ramayana metadata store |
| `backend/mahabharata.index` | FAISS Index | `113,389,101` | `73,821` vectors (`d=384`) | Active Mahabharata FAISS index |
| `backend/mahabharata_meta.pkl` | Pickle | `28,610,820` | `73,821` dicts | Active Mahabharata metadata store |
| `mahabharata.index` *(root)* | FAISS Index | `11,054,637` | `7,197` vectors (`d=384`) | Orphaned/stale index (Book 1 only) |
| `mahabharata_meta.pkl` *(root)* | Pickle | `2,796,473` | `7,197` dicts | Orphaned/stale metadata (Book 1 only) |
| `backend/chats.db` | SQLite3 | `106,496` | `57` chats, `139` messages | Active SQLite chat database |
| `itihasa/train_full.sn.csv` | Text/CSV | `20,553,827` | `75,161` lines | Raw Sanskrit lines (Itihasa train split) |
| `itihasa/train_full.en.csv` | Text/CSV | `13,525,355` | `75,161` lines | Raw English lines (Itihasa train split) |
| `itihasa/dev.sn.csv` (& `itihasa_hf/`) | Text/CSV | `1,725,849` | `6,148` lines | Raw Sanskrit lines (Itihasa dev split) |
| `itihasa/dev.en.csv` (& `itihasa_hf/`) | Text/CSV | `1,133,137` | `6,148` lines | Raw English lines (Itihasa dev split) |
| `itihasa/test.sn.csv` (& `itihasa_hf/`) | Text/CSV | `3,210,768` | `11,721` lines | Raw Sanskrit lines (Itihasa test split) |
| `itihasa/test.en.csv` (& `itihasa_hf/`) | Text/CSV | `2,101,376` | `11,721` lines | Raw English lines (Itihasa test split) |
| `itihasa/train.sn.csv` & `train.en.csv` | Git LFS ptr | `136` each | `3` lines each | Unresolved Git LFS pointers |

#### 3.2 Exact Data Record Schemas (Raw JSON vs. Processed Pickle Metadata)

##### A. Bhagavad Gita ([gita.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/gita.json) -> `backend/gita_meta.pkl`)
- **Raw JSON Record (`gita.json[0]`)**:
```json
{
  "chapter_id": 1,
  "chapter_number": 1,
  "externalId": 1,
  "id": 1,
  "text": "धृतराष्ट्र उवाच\n\nधर्मक्षेत्रे कुरुक्षेत्रे समवेता युयुत्सवः।\n\nमामकाः पाण्डवाश्चैव किमकुर्वत सञ्जय।।1.1।।\n ",
  "title": "Verse 1",
  "verse_number": 1,
  "verse_order": 1,
  "transliteration": "dhṛitarāśhtra uvācha\ndharma-kṣhetre kuru-kṣhetre samavetā yuyutsavaḥ\nmāmakāḥ pāṇḍavāśhchaiva kimakurvata sañjaya\n",
  "word_meanings": "dhṛitarāśhtraḥ uvācha—Dhritarashtra said; dharma-kṣhetre—the land of dharma; kuru-kṣhetre—at Kurukshetra; samavetāḥ—having gathered; yuyutsavaḥ—desiring to fight; māmakāḥ—my sons; pāṇḍavāḥ—the sons of Pandu; cha—and; eva—certainly; kim—what; akurvata—did they do; sañjaya—Sanjay\n"
}
```
- **Processed Metadata Dict (`gita_meta.pkl[0]`)**:
```python
{
  "chapter_number": 1,
  "verse_number": 1,
  "text": "धृतराष्ट्र उवाच\n\nधर्मक्षेत्रे कुरुक्षेत्रे समवेता युयुत्सवः।\n\nमामकाः पाण्डवाश्चैव किमकुर्वत सञ्जय।।1.1।।",
  "transliteration": "dhṛitarāśhtra uvācha\ndharma-kṣhetre kuru-kṣhetre samavetā yuyutsavaḥ\nmāmakāḥ pāṇḍavāśhchaiva kimakurvata sañjaya",
  "meaning": "dhṛitarāśhtraḥ uvācha—Dhritarashtra said; dharma-kṣhetre—the land of dharma; kuru-kṣhetre—at Kurukshetra; samavetāḥ—having gathered; yuyutsavaḥ—desiring to fight; māmakāḥ—my sons; pāṇḍavāḥ—the sons of Pandu; cha—and; eva—certainly; kim—what; akurvata—did they do; sañjaya—Sanjay"
}
```
*(Note: `gita.json` does not have a prose translation field; `word_meanings` is mapped directly to `meaning`.)*

##### B. Ramayana ([ramayana.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/ramayana.json) -> `backend/ramayana_meta.pkl`)
- **Raw JSON Record (`ramayana.json[0]`)**:
```json
{
  "kanda": "Bala Kanda",
  "sarga": 1,
  "shloka": 1,
  "shloka_text": "तपस्स्वाध्यायनिरतं तपस्वी वाग्विदां वरम् । नारदं परिपप्रच्छ वाल्मीकिर्मुनिपुङ्गवम् ।।1.1.1।।",
  "transliteration": "tapassvādhyāyanirataṁ tapasvī vāgvidāṁ varam। nāradaṁ paripapraccha vālmīkir munipuṅgavam।।",
  "translation": "तपस्वी ascetic, वाल्मीकि: Valmiki, तप: स्वाध्यायनिरतम् highly delighted in the practice of religious austerities and study of vedas, वाग्विदां वरम् eloquent among the knowledgeable, मुनिपुङ्गवम् preeminent among sages, नारदम् Narada, परिपप्रच्छ enquired.",
  "explanation": "Ascetic Valmiki enquired of Narada, preeminent among the sages ever engaged in the practice of religious austerities or study of the Vedas and best among the eloquent.",
  "comments": "Saint Narada visits hermitage of Valmiki -- Valmiki queries about a single perfect individual bestowed with all good qualities enumerated by him -- Narada, knower of past, present and future, identifies such a man -- describes virtues, qualities of Sri Rama -- narrates briefly the story of his life."
}
```
- **Processed Metadata Dict (`ramayana_meta.pkl[0]`)**:
```python
{
  "kanda": "Bala Kanda",
  "sarga": 1,
  "shloka_num": 1,
  "text": "तपस्स्वाध्यायनिरतं तपस्वी वाग्विदां वरम् । नारदं परिपप्रच्छ वाल्मीकिर्मुनिपुङ्गवम् ।।1.1.1।।",
  "transliteration": "tapassvādhyāyanirataṁ tapasvī vāgvidāṁ varam। nāradaṁ paripapraccha vālmīkir munipuṅgavam।।",
  "meaning": "तपस्वी ascetic, वाल्मीकि: Valmiki, तप: स्वाध्यायनिरतम् highly delighted in the practice of religious austerities and study of vedas, वाग्विदां वरम् eloquent among the knowledgeable, मुनिपुङ्गवम् preeminent among sages, नारदम् Narada, परिपप्रच्छ enquired.",
  "explanation": "Ascetic Valmiki enquired of Narada, preeminent among the sages ever engaged in the practice of religious austerities or study of the Vedas and best among the eloquent."
}
```
*(Note: The `comments` field from `ramayana.json` is dropped during ingestion.)*

##### C. Mahabharata ([chapter 1.json](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/mahabharata/chapter%201.json) -> `backend/mahabharata_meta.pkl`)
- **Raw JSON Record (`mahabharata/chapter 1.json[0]`)**:
```json
{
  "book": 1,
  "chapter": 1,
  "shloka": 0,
  "text": "नारायणं नमस्कृत्य नरं चैव नरॊत्तमम\nदेवीं सरस्वतीं चैव ततॊ जयम उदीरयेत",
  "transliteration": "nārāyaṇaṃ namaskṛtya naraṃ caiva naròttamama\ndevīṃ sarasvatīṃ caiva tatò jayama udīrayeta"
}
```
- **Processed Metadata Dict (`mahabharata_meta.pkl[0]`)**:
```python
{
  "book": 1,
  "chapter": 1,
  "shloka_num": 0,
  "text": "नारायणं नमस्कृत्य नरं चैव नरॊत्तमम\nदेवीं सरस्वतीं चैव ततॊ जयम उदीरयेत",
  "transliteration": "nārāyaṇaṃ namaskṛtya naraṃ caiva naròttamama\ndevīṃ sarasvatīṃ caiva tatò jayama udīrayeta",
  "meaning": "",
  "explanation": ""
}
```
*(Critical Observation: The Mahabharata JSON corpus contains **NO English translation or word meanings**—only Sanskrit (`text`) and IAST `transliteration` added by `add_transliteration.py`. Both `"meaning"` and `"explanation"` are stored as empty strings `""` in `mahabharata_meta.pkl`.)*

#### 3.3 Exact Chunking Logic & Embedding String Templates
Across all three ingestion scripts, **chunking is strictly 1-to-1 per verse/shloka** (no multi-verse sliding windows, no token-length splitting, and no overlap). Each JSON array element becomes exactly one string in `documents` and one vector in FAISS.

1. **Bhagavad Gita** ([ingest.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest.py#L8-L17) — `format_verse(verse_data)`):
```python
def format_verse(verse_data):
    text = verse_data.get("text", "").strip()
    transliteration = verse_data.get("transliteration", "").strip()
    meaning = verse_data.get("word_meanings", "").strip()
    
    formatted = f"Bhagavad Gita Chapter {verse_data.get('chapter_number')} Verse {verse_data.get('verse_number')}\n"
    formatted += f"Sanskrit Shloka: {text}\n"
    formatted += f"Transliteration: {transliteration}\n"
    formatted += f"Meaning/Translation: {meaning}\n"
    return formatted
```

2. **Ramayana** ([ingest_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest_ramayana.py#L8-L33) — `format_verse(verse_data)`):
```python
def format_verse(verse_data):
    kanda = verse_data.get("kanda", "")
    sarga = verse_data.get("sarga", "")
    shloka = verse_data.get("shloka", "")
    text = verse_data.get("shloka_text", "").strip()
    transliteration = verse_data.get("transliteration", "")
    if transliteration:
        transliteration = transliteration.strip()
    else:
        transliteration = ""
        
    translation = verse_data.get("translation", "")
    if translation: translation = translation.strip()
    else: translation = ""
    
    explanation = verse_data.get("explanation", "")
    if explanation: explanation = explanation.strip()
    else: explanation = ""
    
    formatted = f"Ramayana {kanda} Sarga {sarga} Shloka {shloka}\n"
    formatted += f"Sanskrit Shloka: {text}\n"
    if transliteration:
        formatted += f"Transliteration: {transliteration}\n"
    formatted += f"Meaning/Translation: {translation}\n"
    formatted += f"Explanation: {explanation}\n"
    return formatted
```

3. **Mahabharata** ([ingest_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest_mahabharata.py#L9-L24) — `format_verse(verse_data)`):
```python
def format_verse(verse_data):
    book = verse_data.get("book", "")
    chapter = verse_data.get("chapter", "")
    shloka = verse_data.get("shloka", "")
    text = verse_data.get("text", "").strip()
    transliteration = verse_data.get("transliteration", "")
    if transliteration:
        transliteration = transliteration.strip()
    else:
        transliteration = ""
    
    formatted = f"Mahabharata Book {book} Chapter {chapter} Shloka {shloka}\n"
    formatted += f"Sanskrit Shloka: {text}\n"
    if transliteration:
        formatted += f"Transliteration: {transliteration}\n"
    return formatted
```

---

### 4. Vector Database & FAISS Configuration

#### 4.1 Embedding Model & Vector Dimension
- **Library**: HuggingFace `sentence-transformers` (`5.2.3`) running locally on CPU (`torch==2.12.0+cpu`).
- **Exact Model Identifier**: `'all-MiniLM-L6-v2'`
- **Vector Dimension**: **`384`** (`float32`, 1,536 bytes per vector).
- **Encoding Call**:
  - Ingestion: `model.encode(documents, show_progress_bar=True, convert_to_numpy=True)` followed by `np.array(embeddings_np).astype('float32')`.
  - Query time: `_embed_model.encode([query], convert_to_numpy=True)` followed by `np.array(query_embedding).astype('float32')`.

#### 4.2 FAISS Index Initialization, Storage & Normalization
- **Exact FAISS Index Class**: `faiss.IndexFlatL2(dimension)` (`metric_type = 1`, exact brute-force L2 / squared Euclidean distance search).
- **L2 Normalization**: **No explicit `faiss.normalize_L2` call is made** in `ingest*.py` or `rag*.py` (note: `all-MiniLM-L6-v2` includes a `Normalize` layer at the end of its SentenceTransformer pipeline, so output embeddings have unit L2 norm by default, where L2 distance rank-orders identically to cosine similarity).
- **Persistence**: Serialized to disk via `faiss.write_index(index, "<name>.index")` and loaded via `faiss.read_index("<name>.index")`.

#### 4.3 Metadata Mapping
- FAISS `IndexFlatL2` assigns sequential 0-based integer IDs (`0` to `N-1`) in the exact order vectors are passed to `index.add(embeddings_np)`.
- During ingestion, a parallel Python `list` of `dict` objects (`metadata`) is appended in the exact same loop order and serialized via `pickle.dump(metadata, f)` into `<name>_meta.pkl`.
- At query time, `distances, indices = _index.search(query_embedding, top_k)` returns a 2D array `indices` of shape `(1, top_k)`. Each integer `idx` in `indices[0]` directly indexes the in-memory Python list `_metadata[idx]` (guarded by `if idx >= 0 and idx < len(_metadata):`).

#### 4.4 Retrieval Parameters & Hybrid/Reranking Status

| Scripture Module | `top_k` Default | Distance Metric | Score Threshold Filtering | Keyword Search (BM25) | Reranker (Cross-Encoder) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L68) (Gita) | `top_k: int = 2` | L2 (`IndexFlatL2`) | **`NOT IMPLEMENTED YET`** (`distances` is ignored) | **`NOT IMPLEMENTED YET`** | **`NOT IMPLEMENTED YET`** |
| [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L66) (Ramayana) | `top_k: int = 2` | L2 (`IndexFlatL2`) | **`NOT IMPLEMENTED YET`** (`distances` is ignored) | **`NOT IMPLEMENTED YET`** | **`NOT IMPLEMENTED YET`** |
| [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L66) (Mahabharata) | `top_k: int = 5` | L2 (`IndexFlatL2`) | **`NOT IMPLEMENTED YET`** (`distances` is ignored) | **`NOT IMPLEMENTED YET`** | **`NOT IMPLEMENTED YET`** |

---

### 5. LLM & Gemini 2.5 Flash Integration

#### 5.1 SDK & Model Fallback Chain
- **Active SDK**: `google-genai` (`1.64.0`), imported as `from google import genai` and initialized at module import time via `client = genai.Client(api_key=API_KEY)`.
- **Legacy SDK**: `google-generativeai` (`0.8.6`) is still listed in `requirements.txt` and imported in [list_models.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/list_models.py#L1), but is **not used** by the FastAPI server.
- **Model Fallback Array**: All three RAG modules (`rag.py`, `rag_ramayana.py`, `rag_mahabharata.py`) define an identical 4-model fallback cascade:
```python
MODEL_FALLBACK = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite-001",
]
```
If `client.models.generate_content(...)` raises an exception whose stringified message contains `"429"`, `"503"`, `"UNAVAILABLE"`, or `"EXHAUSTED"`, `generate_with_fallback()` sleeps for 1 second (`time.sleep(1)`) and advances to the next model in `MODEL_FALLBACK`.

#### 5.2 Exact, Verbatim System Prompts and User Prompt Templates

##### A. Bhagavad Gita ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L83-L110))
- **Context String Construction**:
```python
    context_str = ""
    for i, v in enumerate(retrieved_verses):
        context_str += f"--- Verse {i+1} ---\n"
        context_str += f"Chapter: {v.get('chapter_number')}, Verse: {v.get('verse_number')}\n"
        context_str += f"Sanskrit: {v.get('text')}\n"
        context_str += f"Transliteration: {v.get('transliteration')}\n"
        context_str += f"Translation/Meaning: {v.get('meaning')}\n\n"
```
- **Verbatim `system_instruction`**:
```text
You are a polite, authoritative Vedic scholar.
Your task is to answer user questions about the Bhagavad Gita based ONLY on the provided retrieved verses.

If the user sends a general greeting or casual message (e.g., "Hi", "Hello", etc.):
- Simply reply in a friendly, conversational manner and ask how you can act as a guide for them today. Do NOT include any slokas, verses, or translations in this case.

For all other queries, you must STRICTLY follow this exact formatting in your response:

[A philosophical and logical answer to the user's question. Keep this answer short, strictly about two lines maximum.]

Chapter [X], Verse [Y]
[The Original Sanskrit Shloka]
[The Translation/Meaning]

[Provide exactly 2 ways how the user can implement this wisdom in their daily life.]

Do not deviate from this format. Emulate a wise scholar.
```
- **Verbatim User `prompt`**:
```python
prompt = f"User Query: {query}\n\nRetrieved Context:\n{context_str}\n\nPlease answer the user's query."
```

##### B. Ramayana ([rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L81-L109))
- **Context String Construction**:
```python
    context_str = ""
    for i, v in enumerate(retrieved_verses):
        context_str += f"--- Verse {i+1} ---\n"
        context_str += f"Kanda: {v.get('kanda')}, Sarga: {v.get('sarga')}, Shloka: {v.get('shloka_num')}\n"
        context_str += f"Sanskrit: {v.get('text')}\n"
        context_str += f"Transliteration: {v.get('transliteration')}\n"
        context_str += f"Translation/Meaning: {v.get('meaning')}\n"
        context_str += f"Explanation: {v.get('explanation')}\n\n"
```
- **Verbatim `system_instruction`**:
```text
You are a polite, authoritative Vedic scholar.
Your task is to answer user questions about the Ramayana based ONLY on the provided retrieved verses.

If the user sends a general greeting or casual message (e.g., "Hi", "Hello", etc.):
- Simply reply in a friendly, conversational manner and ask how you can act as a guide for them today. Do NOT include any slokas, verses, or translations in this case.

For all other queries, you must STRICTLY follow this exact formatting in your response:

[A philosophical and logical answer to the user's question. Keep this answer short, strictly about two lines maximum.]

[Kanda Name], Sarga [X], Shloka [Y]
[The Original Sanskrit Shloka]
[The Translation/Meaning]

[Provide exactly 2 ways how the user can implement this wisdom in their daily life.]

Do not deviate from this format. Emulate a wise scholar.
```
- **Verbatim User `prompt`**:
```python
prompt = f"User Query: {query}\n\nRetrieved Context:\n{context_str}\n\nPlease answer the user's query."
```

##### C. Mahabharata ([rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L82-L120))
- **Context String Construction**:
```python
    context_str = ""
    for i, v in enumerate(retrieved_verses):
        context_str += f"--- Verse {i+1} ---\n"
        context_str += f"Book: {v.get('book')}, Chapter: {v.get('chapter')}, Shloka: {v.get('shloka_num')}\n"
        context_str += f"Sanskrit: {v.get('text')}\n"
        context_str += f"Transliteration: {v.get('transliteration')}\n\n"
```
- **Verbatim `system_instruction`**:
```text
You are a wise and authoritative Vedic scholar specializing in the Mahabharata.
Your duty is to illuminate the profound wisdom of the Mahabharata for the user.

GUIDELINES FOR YOUR WISDOM:
1. HOLISTIC UNDERSTANDING: Use the provided retrieved verses as your primary foundation. However, as a master scholar, you may use your internal knowledge of the Mahabharata to weave a coherent, philosophical, and logical answer that addresses the user's query directly.
2. SCHOLARLY TONE: Speak with the grace, depth, and clarity of a wise oracle. Your words should inspire and educate.
3. HANDLING GAPS: If the retrieved verses do not perfectly answer the query, find the closest philosophical connection. Explain the broader principle (Dharma, Karma, Duty, etc.) that the verses represent and how it answers the user's intent.
4. DO NOT SAY "NOT DIRECTLY ADDRESSED": Your goal is to guide the user. Avoid rejecting queries unless they are completely unrelated to Indian epics. Even then, try to pivot to a relevant Mahabharata teaching.

If the user sends a general greeting or casual message (e.g., "Hi", "Hello", etc.):
- Simply reply in a friendly, conversational manner and ask how you can guide them through the secrets of the Mahabharata today. Do NOT include any shlokas or translations.

For all other queries, you must STRICTLY follow this exact format:

[A profound, logical, and scholarly answer to the query (2-4 sentences). Ground this in the retrieved context but ensure it flows naturally.]

Mahabharata, Book [X], Chapter [Y], Shloka [Z]
[The Original Sanskrit Shloka from the most relevant retrieved verse]
[The Transliteration from the same most relevant verse]
Translation: [A precise, meaningful English translation of the Sanskrit verse provided above]

Life Applications:
1. [A concrete, practical way to apply this wisdom in modern daily life]
2. [Another concrete, practical way to apply this wisdom in modern daily life]

Accuracy to the spirit of the Mahabharata is your highest duty.
```
- **Verbatim User `prompt`**:
```python
prompt = f"User Query: {query}\n\nRetrieved Context (foundation for your answer):\n{context_str}\n\nPlease provide your scholarly guidance."
```

#### 5.3 Generation Configuration Parameters
Configured via `genai.types.GenerateContentConfig(system_instruction=system_instruction, **(config_kwargs or {}))`:

| Parameter | `rag.py` (Gita) | `rag_ramayana.py` (Ramayana) | `rag_mahabharata.py` (Mahabharata) |
| :--- | :--- | :--- | :--- |
| `system_instruction` | Set (see 5.2.A) | Set (see 5.2.B) | Set (see 5.2.C) |
| `temperature` | Not set (SDK default) | Not set (SDK default) | `0.3` |
| `top_p` | Not set (SDK default) | Not set (SDK default) | `0.95` |
| `top_k` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` |
| `max_output_tokens` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` |
| `response_mime_type` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` |
| `response_schema` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` |
| `thinking_config` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` | `NOT IMPLEMENTED YET` |

#### 5.4 Multi-Turn Memory vs. Persistence Disconnect
- **Database & UI Persistence**: Multi-turn chat sessions are stored in SQLite (`backend/chats.db`, tables `chats` and `messages`) via [database.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/database.py) and rendered in the UI when switching chats.
- **LLM Context Window**: **100% Stateless per query (`NOT IMPLEMENTED YET` for LLM multi-turn context)**. In [main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L66-L74), `chat_endpoint` never loads prior messages from `database.get_messages(chat_id)` before calling `retrieve_verses(request.query)` or `generate_answer(request.query, verses)`. Each call to Gemini sends only the single current `request.query` and the newly retrieved verses.

---

### 6. Backend API, Concurrency & State Management

#### 6.1 API Endpoints Specification
Defined in [main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py):

| Route Path | HTTP Method | Handler Function | Request Payload Schema | Response Payload Schema |
| :--- | :--- | :--- | :--- | :--- |
| `/api/chats` | `POST` | `create_chat_endpoint(req: CreateChatRequest = None)` | `CreateChatRequest`:<br>`{ "text_type": str = "GITA" }` *(optional body)* | `{ "chat_id": str (UUID4), "text_type": str }` |
| `/api/chats` | `GET` | `get_chats_endpoint()` | None | `List[Dict]`:<br>`[{ "id": str, "title": str, "text_type": str, "created_at": str, "updated_at": str }, ...]` ordered by `updated_at DESC` |
| `/api/chats/{chat_id}` | `GET` | `get_chat_history_endpoint(chat_id: str)` | Path param: `chat_id: str` | `List[Dict]`:<br>`[{ "role": "user"\|"bot", "content": str, "created_at": str }, ...]` ordered by `created_at ASC` |
| `/api/chat` | `POST` | `chat_endpoint(request: ChatRequest)` | `ChatRequest`:<br>`{ "query": str, "chat_id": Optional[str] = None, "text_type": str = "GITA" }` | `ChatResponse`:<br>`{ "answer": str }` *(or HTTP 400 `{"detail": "Query cannot be empty."}`)* |

#### 6.2 Concurrency Model & Streaming Status
- **Handler Declarations**: All 4 route handlers in [main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L34-L57) are declared with `async def` (`async def create_chat_endpoint`, `async def get_chats_endpoint`, `async def get_chat_history_endpoint`, `async def chat_endpoint`).
- **Event Loop Blocking**: Even though the handlers are declared `async def`, every function they invoke inside (`database.*`, `rag*.retrieve_verses`, `rag*.generate_answer`, `time.sleep(1)`, `sqlite3.connect()`, `SentenceTransformer.encode()`, `client.models.generate_content()`) is **100% synchronous**. In FastAPI/Starlette, calling synchronous blocking I/O and CPU-bound functions inside an `async def` endpoint **blocks the main asyncio event loop thread** for the entire duration of the request.
- **Streaming**: **`NOT IMPLEMENTED YET`**. Neither `StreamingResponse` nor Server-Sent Events (SSE) is used; the backend waits for the full LLM text completion before returning a single JSON object `ChatResponse(answer=answer)`.

#### 6.3 FAISS Index & Embedding Model Runtime Loading
- Each RAG module (`rag.py`, `rag_ramayana.py`, `rag_mahabharata.py`) maintains three module-level globals initialized to `None`:
  ```python
  _index = None
  _metadata = None
  _embed_model = None
  ```
- **Lazy Initialization on First Request**: They are **not** loaded in a FastAPI `@app.on_event("startup")` or `lifespan` context manager. Instead, `load_data()` is called on the first `retrieve_verses()` invocation for that scripture type and cached in those module globals for subsequent requests.
- **Duplicate Model Instantiation**: Because `rag.py`, `rag_ramayana.py`, and `rag_mahabharata.py` each maintain their own independent `_embed_model` global variable, querying all three scriptures in one server process loads **three separate copies of `SentenceTransformer('all-MiniLM-L6-v2')`** into RAM!

#### 6.4 Caching, Rate Limiting, Authentication & Database Connections
- **Database**: Local **SQLite3** file `backend/chats.db` accessed via raw `sqlite3.connect("chats.db")` on every function call in [database.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/database.py) (opens and closes a new connection per query; no connection pool). `database.init_db()` is called at import time on line 10 of `main.py`.
  - Table `chats`: `id TEXT PRIMARY KEY`, `title TEXT`, `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`, `updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`, `text_type TEXT DEFAULT 'GITA'`.
  - Table `messages`: `id INTEGER PRIMARY KEY AUTOINCREMENT`, `chat_id TEXT`, `role TEXT`, `content TEXT`, `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`, `FOREIGN KEY (chat_id) REFERENCES chats (id)`.
- **External Databases (Supabase, PostgreSQL, Redis)**: **`NOT IMPLEMENTED YET`**.
- **Query / Embedding / Response Caching**: **`NOT IMPLEMENTED YET`**.
- **Inbound API Rate Limiting**: **`NOT IMPLEMENTED YET`** (only outbound Gemini 429/503 model fallback exists).
- **Authentication / Authorization**: **`NOT IMPLEMENTED YET`**. All chats in `chats.db` are globally shared across all clients; CORS is wide open (`allow_origins=["*"]`, `allow_credentials=True`).

---

### 7. Frontend / Mobile UI Architecture

#### 7.1 Framework & Target Platforms
- **Framework**: React `^19.2.0` (functional components with React Hooks) + Vite `^7.3.1` + Vanilla CSS ([App.css](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.css), [index.css](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/index.css)) + `lucide-react` (`^0.575.0`) icons.
- **Target Platforms**: Desktop and mobile web browsers via responsive CSS media queries (`@media (min-width: 769px)`, `@media (max-width: 900px)`, `@media (max-width: 640px)`, `@media (max-width: 480px)`). Native mobile apps (Flutter / React Native) are **`NOT IMPLEMENTED YET`**.

#### 7.2 Screens, Components & State Management
The entire UI is implemented inside a single monolithic component `App` in [App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx) (with helper function `renderCategoryIcon(id)` at lines 7–74). No router (`react-router-dom`) or external state library (Redux, Zustand, Context API) is used.

**Local `useState` / `useRef` State Variables ([App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L77-L85)):**
1. `currentView` (`'LANDING'` | `'SUBMENU'` | `'CHAT'`, default `'LANDING'`) — controls the active view screen:
   - **`LANDING` View** (lines 264–314): Renders cosmic glow auras, floating particles, hero banner (`"Ancient Wisdom, Modern Quest"`), and a 6-card `category-grid`:
     - `Vedas` (`disabled: true`)
     - `Smritis` (`disabled: false` -> transitions `currentView` to `'SUBMENU'`)
     - `Puranas` (`disabled: true`)
     - `Rishis` (`disabled: true`)
     - `Shastras` (`disabled: true`)
     - `Bhagavadpadas` (`disabled: true`)
   - **`SUBMENU` View** (lines 316–348): Renders 3 selectable cards under Smritis:
     - `Bhagavad Gita ("The Song of God")` -> calls `handleTextClick('GITA')`
     - `Ramayana ("The Epic of Rama")` -> calls `handleTextClick('RAMAYANA')`
     - `Mahabharata ("The Great Battle of Dharma")` -> calls `handleTextClick('MAHABHARATA')`
   - **`CHAT` View** (lines 350–395): Renders the glassmorphic chat window with `"Back to Smritis"` header button, scrollable message list (`.chat-messages`), loading spinner (`"Consulting the texts..."`), and input form (`.chat-input`). Dynamic background image changes per scripture (`/1.jpg` for Ramayana, `/2.jpg` for Mahabharata, `/3.jpg` for Gita, `/bg.jpg` for Landing/Submenu).
2. `messages` (`Array<{role: string, content: string}>`, default `[]`) — messages displayed in the active chat pane.
3. `inputValue` (`string`, default `''`) — controlled input for the chat text box.
4. `isLoading` (`boolean`, default `false`) — disables input and shows `<Loader2 className="animate-spin" />` while awaiting `/api/chat`.
5. `chatHistory` (`Array`, default `[]`) — list of past chat sessions populated from `GET /api/chats`.
6. `currentChatId` (`string | null`, default `null`) — UUID of the active chat session.
7. `currentTextType` (`'GITA'` | `'RAMAYANA'` | `'MAHABHARATA'`, default `'GITA'`) — active scripture corpus selector.
8. `isSidebarOpen` (`boolean`, default `false`) — controls mobile slide-out drawer visibility (`.history-sidebar`, permanently visible on desktop `>= 769px`), which also offers `+ New Gita Chat`, `+ New Ramayana Chat`, and `+ New Mahabharata Chat` buttons.
9. `messagesEndRef` (`useRef(null)`) — target element for smooth auto-scrolling on `messages` or `isLoading` state updates.

#### 7.3 Frontend-to-Backend Communication
- The client communicates **exclusively** with the FastAPI backend via relative `/api/*` paths using the browser's native `fetch()` API (no external API calls are made from the browser, except loading Google Fonts `Cinzel` and `Outfit` in `index.html`).
- In development, [vite.config.js](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/vite.config.js#L9-L14) proxies `/api` requests:
```javascript
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8005',
        changeOrigin: true,
      }
    }
```

---

### 8. End-to-End Execution Trace (Minute-Level Walkthrough)

Below is the exact, step-by-step execution trace when a user submits a question in the chat UI:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Frontend (App.jsx)
    participant Vite as Vite Proxy (vite.config.js)
    participant API as FastAPI (main.py)
    participant DB as SQLite (database.py)
    participant RAG as RAG Module (rag*.py)
    participant FAISS as SentenceTransformer + FAISS
    participant LLM as Gemini API (google-genai)

    User->>UI: Taps Send / Submits Form
    UI->>UI: handleSendMessage(e) updates messages & isLoading=true
    UI->>Vite: POST /api/chat {query, chat_id, text_type}
    Vite->>API: Proxy to http://127.0.0.1:8005/api/chat
    API->>DB: database.add_message(chat_id, 'user', query)
    API->>RAG: retrieve_verses(query)
    RAG->>FAISS: load_data() (lazy load) & _embed_model.encode([query])
    FAISS-->>RAG: float32 vector (1, 384) -> _index.search(vec, top_k)
    RAG->>RAG: Map indices[0] -> _metadata[idx]
    API->>RAG: generate_answer(query, verses)
    RAG->>LLM: generate_with_fallback(prompt, system_instruction)
    LLM-->>RAG: response.text
    API->>DB: database.add_message(chat_id, 'bot', answer)
    API-->>UI: 200 OK {"answer": answer}
    UI->>UI: Append bot message, setIsLoading(false), scrollToBottom()
```

1. **User Form Submission ([App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L380-L393))**:
   - User types a query into `<input>` ([App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L382-L388), updating `inputValue` via `onChange` on line 386) and clicks `<button type="submit" className="send-btn">` (line 389), triggering `<form onSubmit={handleSendMessage}>` (line 380).
2. **Client Optimistic UI Update ([App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L172-L180))**:
   - `handleSendMessage(e)` calls `e.preventDefault()` (line 173) and validates `if (!inputValue.trim() || isLoading) return;` (line 174).
   - Trims input (`const query = inputValue.trim();`, line 176), appends `{ role: 'user', content: query }` to `messages` state (line 177), clears `inputValue` to `''` (line 178), and sets `isLoading(true)` (line 179).
   - The `useEffect` hook ([App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L100-L102)) fires and calls `scrollToBottom()` (lines 96–98), scrolling `messagesEndRef` into view.
3. **HTTP Request Dispatch & Vite Dev Proxy ([App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L182-L186) -> [vite.config.js](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/vite.config.js#L9-L14))**:
   - `fetch(API_URL, ...)` (`API_URL = '/api/chat'`, line 5) sends an HTTP `POST` request with JSON body `JSON.stringify({ query, chat_id: currentChatId, text_type: currentTextType })` (lines 182–186).
   - Vite's dev server proxy intercepts `/api/chat` and forwards it to `http://127.0.0.1:8005/api/chat` ([vite.config.js](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/vite.config.js#L10-L13)).
4. **FastAPI Route Entry & User Message Persistence ([main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L56-L64) -> [database.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/database.py#L67-L81))**:
   - FastAPI validates the JSON body against `ChatRequest` ([main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L22-L25)) and invokes `chat_endpoint(request: ChatRequest)` (line 57).
   - Checks `if not request.query.strip(): raise HTTPException(status_code=400, ...)` (lines 58–59).
   - If `request.chat_id` is truthy (lines 61–63), calls `database.add_message(chat_id, 'user', request.query)` ([database.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/database.py#L67-L81)):
     - Connects to `chats.db` (line 68), inserts the `'user'` row into `messages` (line 70), updates `chats.updated_at` (line 71), and if `title == "New Chat"` and `msg_count <= 2` (lines 74–76), updates `chats.title` to the first 30 characters of `content` (lines 77–78), then commits and closes (lines 80–81).
5. **Scripture Branching & Lazy Resource Loading ([main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L66-L74))**:
   - `main.py` branches on `request.text_type`:
     - `"RAMAYANA"` -> [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L66) (lines 66–68)
     - `"MAHABHARATA"` -> [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L66) (lines 69–71)
     - Default (`"GITA"`) -> [rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L68) (lines 72–74)
   - Inside `retrieve_verses()`, `load_data()` is called ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L50-L66) / [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L48-L64) / [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L48-L64)), which lazy-loads `SentenceTransformer('all-MiniLM-L6-v2')`, `faiss.read_index("<corpus>.index")`, and `pickle.load(open("<corpus>_meta.pkl", "rb"))` if not yet in memory.
6. **Query Embedding Generation & FAISS Search ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L71-L74) / [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L69-L72) / [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L70-L73))**:
   - `_embed_model.encode([query], convert_to_numpy=True)` encodes the user's query string into a `(1, 384)` numpy array and casts it to `float32`.
   - `distances, indices = _index.search(query_embedding, top_k)` performs exact L2 nearest-neighbor search (`top_k=2` for Gita/Ramayana; `top_k=5` for Mahabharata).
7. **Metadata Lookup ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L76-L81) / [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L74-L79) / [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L75-L80))**:
   - Iterates `for idx in indices[0]:` and appends `_metadata[idx]` to `results` if `0 <= idx < len(_metadata)`.
8. **Prompt Construction ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L83-L110) / [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L81-L109) / [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L82-L118))**:
   - `generate_answer(query, verses)` formats each retrieved verse dictionary into `context_str` (`--- Verse {i+1} --- ...`), defines the scripture-specific `system_instruction`, and constructs `prompt` combining `query` and `context_str`.
9. **Gemini 2.5 Flash API Call with Fallback ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L24-L44) / [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L23-L42) / [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L23-L42))**:
   - `generate_with_fallback()` iterates through `MODEL_FALLBACK` starting with `"gemini-2.5-flash"`.
   - Builds `cfg = genai.types.GenerateContentConfig(system_instruction=system_instruction, **(config_kwargs or {}))` and calls `client.models.generate_content(model=model, contents=prompt, config=cfg)`.
   - Returns `response.text` (line 37 in `rag.py`, line 35 in `rag_ramayana.py` and `rag_mahabharata.py`).
10. **Bot Message Persistence & HTTP Response ([main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L76-L88))**:
    - If `chat_id` is present, calls `database.add_message(chat_id, 'bot', answer)` (lines 76–77), inserting the bot message into `chats.db`.
    - Returns `ChatResponse(answer=answer)` (line 79), serialized by FastAPI as `{"answer": "..."}` (or if an exception occurred, catches it on lines 80–88 and returns a graceful error message inside `ChatResponse(answer=answer)` with HTTP 200 without saving to the DB).
11. **Frontend Response Parsing & UI Rendering ([App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L192-L203), [App.jsx](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.jsx#L361-L368))**:
    - `const data = await response.json();` (line 192) parses the JSON payload.
    - `setMessages((prev) => [...prev, { role: 'bot', content: data.answer }]);` (line 193) appends the bot response.
    - If `messages.length <= 2` (line 196), calls `fetchChats()` (line 197) so the sidebar reflects the newly auto-generated chat title from `database.py`.
    - `finally` block sets `setIsLoading(false)` (line 202).
    - React re-renders `.chat-messages` (lines 361–368), rendering `msg.content` inside `<div className="bot-response">` with `white-space: pre-wrap` ([App.css](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/src/App.css#L449-L451)), and `useEffect` scrolls to `messagesEndRef`.

---

### 9. Current Bottlenecks & Technical Debt Spotted in Code

#### 9.1 Hardcoded Paths & Port Mismatch
1. **Port Mismatch Between Docs (`8000`) and Vite Proxy (`8005`)**:
   - [README.md](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/README.md#L58) instructs developers to run `uvicorn main:app --host 0.0.0.0 --reload` (which defaults to port **`8000`**), whereas [vite.config.js](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/frontend/vite.config.js#L11) proxies `/api` to `http://127.0.0.1:8005`. Running Uvicorn without `--port 8005` causes all frontend API requests to fail with `502 Bad Gateway` / `ECONNREFUSED`.
2. **Hardcoded Legacy Absolute Paths from Another Machine/Directory**:
   - [add_transliteration.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/add_transliteration.py#L19) hardcodes `mahabharata_dir = r"c:\PHANI PERSONAL\PHANI PERSONAL 1\dharmadesham\mahabharata"`.
   - [test_faiss.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/test_faiss.py#L8) hardcodes `base_path = r"c:\PHANI PERSONAL\PHANI PERSONAL 1\dharmadesham\backend"`.
   - Both paths fail if executed in the current workspace (`c:\Users\phani\Downloads\Mine\Repos\dharmadesham\dharmadesham`).
3. **Working-Directory Dependent Relative Paths**:
   - [database.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/database.py#L4) (`DB_FILE = "chats.db"`), [rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L56-L64) (`"gita.index"`, `"gita_meta.pkl"`), [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L54-L62), [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L54-L62), [ingest.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest.py#L21) (`"../gita.json"`), and [ingest_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest_ramayana.py#L37) (`"../ramayana.json"`) all rely on the process current working directory (`CWD`) being `backend/`. Starting `uvicorn backend.main:app` from the repo root fails to find the indices and creates an empty `chats.db` in the root directory. (This also explains the orphaned `mahabharata.index` and `mahabharata_meta.pkl` files sitting in the repo root!)

#### 9.2 Event Loop Blocking Inside `async def` Endpoints
- In [main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L34-L88), all endpoints are declared `async def`, which tells FastAPI to run them directly on the main `asyncio` event loop rather than in a worker threadpool.
- Inside `chat_endpoint` ([main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L57-L88)):
  - `SentenceTransformer.encode()` (CPU-bound PyTorch inference),
  - `faiss.read_index()` / `pickle.load()` (disk I/O up to 142 MB for Mahabharata),
  - `client.models.generate_content()` (synchronous network I/O taking 2–10 seconds),
  - `time.sleep(1)` ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L41)) during rate-limit fallback, and
  - `sqlite3.connect()` ([database.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/database.py#L6-L7))
  all execute synchronously on the event loop, freezing the entire FastAPI server for all concurrent users during every request.

#### 9.3 Memory Bloat & Redundant Model Loading
1. **3x Redundant Embedding Model in RAM**: `rag.py`, `rag_ramayana.py`, and `rag_mahabharata.py` are near-duplicate files that each instantiate their own global `_embed_model = SentenceTransformer('all-MiniLM-L6-v2')` ([rag.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag.py#L53), [rag_ramayana.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_ramayana.py#L51), [rag_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/rag_mahabharata.py#L51)). This triples PyTorch model memory overhead (~360 MB instead of ~120 MB).
2. **Duplicate `itihasa/` and `itihasa_hf/` Folders**: Both directories contain identical copies of `dev.en.csv`, `dev.sn.csv`, `test.en.csv`, `test.sn.csv`, and `itihasa.py` (~8 MB duplicated), plus orphaned root-level `mahabharata.index` (11 MB) and `mahabharata_meta.pkl` (2.8 MB).

#### 9.4 RAG Retrieval Quality & Multilingual Embedding Mismatch
1. **English-Only Embedding Model Searching Untranslated Sanskrit in Mahabharata**:
   - `all-MiniLM-L6-v2` is an English sentence embedding model trained primarily on English text and is not a multilingual or Sanskrit-aware model.
   - In [ingest_mahabharata.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/ingest_mahabharata.py#L9-L24), the embedded document string contains **only** `"Mahabharata Book {book} Chapter {chapter} Shloka {shloka}\nSanskrit Shloka: {text}\nTransliteration: {transliteration}\n"`—**no English translation exists in the Mahabharata index**.
   - Consequently, when a user asks an English question (e.g., `"What did Bhishma say about Dharma?"`), `all-MiniLM-L6-v2` compares an English query vector against Devanagari + IAST transliterated Sanskrit vectors, resulting in poor semantic similarity and forcing Gemini (`rag_mahabharata.py`) to rely heavily on its parametric knowledge (`GUIDELINE 1 & 3`).

#### 9.5 Error Handling, Reliability & Security Risks
1. **Null `client` Crash When `GEMINI_API_KEY` is Missing**:
   - In `rag*.py` (lines 12–14), `client = None` if `API_KEY` is missing or equals `"YOUR_API_KEY_HERE"`. When `generate_with_fallback()` calls `client.models.generate_content(...)`, it raises `AttributeError: 'NoneType' object has no attribute 'models'`.
2. **Raw Exception Leakage to Client UI**:
   - In [main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L85), any unhandled exception is formatted directly into the bot message returned to the user: `answer = f"The Oracle faced an unexpected disturbance: {error_msg}"` with HTTP status `200 OK`, exposing internal stack/SDK error details to the client.
3. **Permissive CORS & Zero Authentication**:
   - [main.py](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/main.py#L14-L20) configures `allow_origins=["*"]` with `allow_credentials=True`, and `/api/chats` exposes every user's chat history globally without session isolation or authentication.
4. **Unpinned `requirements.txt`**:
   - [requirements.txt](file:///c:/Users/phani/Downloads/Mine/Repos/dharmadesham/dharmadesham/backend/requirements.txt) has zero version pins, and includes both deprecated `google-generativeai` and current `google-genai`.

