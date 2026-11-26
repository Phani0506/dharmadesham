"""
Scoped Hybrid Retrieval Engine for Dharmadesham.
Combines Dense Semantic Embeddings (FAISS) + Sparse BM25 Keyword Search (SQLite FTS5)
via Reciprocal Rank Fusion (RRF, k=60) with strict scripture scoping.
"""

import os
import re
import sqlite3
import numpy as np
import faiss
from pathlib import Path
from pydantic import BaseModel
from typing import Optional, Literal
from sentence_transformers import SentenceTransformer

from corpus_schema import DEFAULT_DB_PATH, to_ascii_iast, normalize_devanagari

BACKEND_DIR = Path(__file__).resolve().parent
INDEXES_DIR = BACKEND_DIR / "indexes"
INDEXES_DIR.mkdir(exist_ok=True)

ENGLISH_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "but", "if", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "can", "what", "which", "who", "whom", "whose",
    "when", "where", "why", "how", "this", "that", "these", "those", "it", "its",
    "he", "she", "they", "them", "their", "his", "her", "him", "one", "all",
    "any", "some", "no", "not", "only", "very", "just", "about", "into", "through",
    "during", "before", "after", "above", "below", "between", "out", "off", "over",
    "under", "again", "further", "then", "once", "here", "there", "up", "down",
    "more", "most", "other", "such", "than", "too", "so", "say", "says", "said",
    "tell", "explain", "describe", "mean", "means", "context", "upon", "unto",
    "yet", "also", "like", "give", "gives", "given", "make", "makes", "made",
    "without", "within", "towards", "toward", "against", "among", "around",
    "whether", "while", "because", "although", "though", "since", "until",
    # Scripture-scoping boilerplate (already enforced via WHERE v.scripture = ?)
    "bhagavad", "gita", "ramayana", "mahabharata", "shloka", "verse", "verses",
    "chapter", "sarga", "kanda", "book", "parva", "scripture", "scriptures",
})

CITATION_REF_RE = re.compile(r"\b\d{1,2}\.\d{1,3}(?:\.\d{1,3})?\b")
QUOTED_PHRASE_RE = re.compile(r'"([^"]+)"')
TOKEN_SPLIT_RE = re.compile(r"[^\w\u0900-\u097FāīūṛṝḷḹēōṃḥñṅṇṭḍśṣĀĪŪṚṜḶḸĒŌṂḤÑṄṆṬḌŚṢ\.]+")

class RetrievedCandidate(BaseModel):
    id: str
    scripture: str
    source_reference: str
    sanskrit: str
    transliteration: str = ""
    word_meaning: str = ""
    translation: str = ""
    commentary: Optional[str] = None
    source_status: str
    translation_status: str
    data_status: str
    dense_cosine: float = 0.0
    dense_rank: int = 999
    fts_bm25: float = 0.0
    fts_rank: int = 999
    rrf_score: float = 0.0

class HybridRetriever:
    """
    Production-grade hybrid retriever combining FAISS dense vector search
    with SQLite FTS5 sparse keyword BM25 ranking.
    """
    def __init__(
        self,
        db_path: Path = DEFAULT_DB_PATH,
        model_name: str = "all-MiniLM-L6-v2",
        embed_model: Optional[SentenceTransformer] = None
    ):
        self.db_path = db_path
        self.model_name = model_name
        self.embed_model = embed_model
        
        # Dense indexes per scripture
        self.faiss_indexes = {}
        self.faiss_id_maps = {}
        
    def get_embed_model(self) -> SentenceTransformer:
        if self.embed_model is None:
            self.embed_model = SentenceTransformer(self.model_name)
        return self.embed_model

    def build_dense_index(self, scripture: str, show_progress: bool = False):
        """Builds or rebuilds FAISS IndexFlatIP (inner product on normalized vectors = cosine sim)."""
        model = self.get_embed_model()
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        
        rows = c.execute(
            "SELECT id, source_reference, sanskrit, transliteration, word_meaning, translation FROM verses WHERE scripture = ? ORDER BY sequence_order",
            (scripture,)
        ).fetchall()
        conn.close()
        
        if not rows:
            return
            
        doc_texts = []
        doc_ids = []
        for r in rows:
            v_id, s_ref, skt, trl, wm, trans = r
            # Rich document text for embedding
            text_parts = [s_ref, skt]
            if trl: text_parts.append(trl)
            if wm: text_parts.append(wm)
            if trans: text_parts.append(trans)
            doc_texts.append("\n".join(text_parts))
            doc_ids.append(v_id)
            
        embeddings = model.encode(doc_texts, batch_size=128, show_progress_bar=show_progress, convert_to_numpy=True)
        # L2-normalize vectors so Inner Product equals Cosine Similarity
        faiss.normalize_L2(embeddings)
        embeddings = embeddings.astype('float32')
        
        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(embeddings)
        
        idx_path = INDEXES_DIR / f"{scripture.lower()}_dense.index"
        faiss.write_index(index, str(idx_path))
        
        self.faiss_indexes[scripture] = index
        self.faiss_id_maps[scripture] = doc_ids
        
    def load_dense_index(self, scripture: str):
        """Loads dense index from disk if available, else builds it."""
        if scripture in self.faiss_indexes:
            return
        idx_path = INDEXES_DIR / f"{scripture.lower()}_dense.index"
        if idx_path.exists():
            self.faiss_indexes[scripture] = faiss.read_index(str(idx_path))
            conn = sqlite3.connect(self.db_path)
            c = conn.cursor()
            rows = c.execute(
                "SELECT id FROM verses WHERE scripture = ? ORDER BY sequence_order",
                (scripture,)
            ).fetchall()
            conn.close()
            self.faiss_id_maps[scripture] = [r[0] for r in rows]
        else:
            self.build_dense_index(scripture)

    @staticmethod
    def _escape_fts_term(term: str) -> str:
        """Safely quote and escape a term for FTS5 MATCH syntax."""
        safe = term.replace('"', '""').strip()
        return f'"{safe}"' if safe else ""

    def build_fts5_query(self, query: str) -> str:
        """
        Builds a safe, robust, OR-based FTS5 MATCH expression:
        - Preserves exact quoted phrases and dotted verse citations (e.g. 2.47, 6.10).
        - Strips English stopwords and punctuation while preserving Devanagari & IAST tokens.
        - Expands each meaningful token with its normalized Devanagari and ASCII-folded IAST forms.
        - Deduplicates terms and combines with explicit OR so BM25 ranks by term overlap.
        - Returns empty string if no searchable terms remain.
        """
        if not query or not query.strip():
            return ""

        clauses: list[str] = []
        seen_terms: set[str] = set()

        # 1. Extract explicit quoted phrases first
        for phrase in QUOTED_PHRASE_RE.findall(query):
            cleaned_phrase = " ".join(phrase.strip().split())
            if cleaned_phrase and cleaned_phrase.lower() not in seen_terms:
                seen_terms.add(cleaned_phrase.lower())
                escaped = self._escape_fts_term(cleaned_phrase)
                if escaped:
                    clauses.append(escaped)

        # 2. Extract exact citation references (e.g. 2.47, 6.10, 1.1.1)
        for ref in CITATION_REF_RE.findall(query):
            if ref not in seen_terms:
                seen_terms.add(ref)
                escaped = self._escape_fts_term(ref)
                if escaped:
                    clauses.append(escaped)

        # 3. Extract meaningful word tokens (strip possessives like Arjuna's -> Arjuna)
        stripped = re.sub(r"['’]s\b", "", query)
        raw_tokens = TOKEN_SPLIT_RE.split(stripped)

        for raw in raw_tokens:
            tok = raw.strip("._-")
            if not tok:
                continue

            # Skip pure citations already added above
            if CITATION_REF_RE.fullmatch(tok):
                continue

            has_devanagari = any("\u0900" <= ch <= "\u097F" for ch in tok)
            has_iast = any(ch in "āīūṛṝḷḹēōṃḥñṅṇṭḍśṣ" for ch in tok.lower())

            # Filter English stopwords only for plain ASCII tokens
            if not has_devanagari and not has_iast:
                low = tok.lower()
                if low in ENGLISH_STOPWORDS or len(low) <= 1:
                    continue

            variants: list[str] = []
            for cand in (tok, to_ascii_iast(tok), normalize_devanagari(tok)):
                c = cand.strip("._-")
                if not c:
                    continue
                key = c.lower()
                if key not in seen_terms:
                    seen_terms.add(key)
                    escaped = self._escape_fts_term(c)
                    if escaped:
                        variants.append(escaped)

            if variants:
                clauses.extend(variants)

        if not clauses:
            return ""

        return " OR ".join(clauses)

    def retrieve_sparse(self, query: str, scripture: str, top_k: int = 50) -> list[tuple[str, float, int]]:
        """
        Executes sparse FTS5 query with weighted BM25 ranking.
        SQLite FTS5 bm25() returns more negative numbers for better matches,
        so ORDER BY score ASC places the highest-relevance match at rank 1.
        Returns list of (verse_id, bm25_score, rank).
        """
        fts_match_expr = self.build_fts5_query(query)
        if not fts_match_expr:
            return []

        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        # Weighted BM25 across columns:
        # (id:0, scripture:0, source_reference:2.5, sanskrit:2.5, sanskrit_norm:2.0,
        #  transliteration:2.0, transliteration_ascii:1.8, word_meaning:1.5, translation:2.0)
        try:
            sql = """
                SELECT v.id, bm25(verses_fts, 0.0, 0.0, 2.5, 2.5, 2.0, 2.0, 1.8, 1.5, 2.0) as score
                FROM verses_fts
                JOIN verses v ON verses_fts.rowid = v.rowid
                WHERE verses_fts MATCH ? AND v.scripture = ?
                ORDER BY score ASC
                LIMIT ?
            """
            rows = c.execute(sql, (fts_match_expr, scripture, top_k)).fetchall()
        except sqlite3.OperationalError:
            rows = []

        conn.close()
        return [(r[0], float(r[1]), idx + 1) for idx, r in enumerate(rows)]

    def retrieve_dense(self, query: str, scripture: str, top_k: int = 50) -> list[tuple[str, float, int]]:
        """
        Executes FAISS dense cosine similarity query.
        Returns list of (verse_id, cosine_score, rank).
        """
        self.load_dense_index(scripture)
        if scripture not in self.faiss_indexes or not self.faiss_id_maps[scripture]:
            return []
            
        index = self.faiss_indexes[scripture]
        id_map = self.faiss_id_maps[scripture]
        model = self.get_embed_model()
        
        q_emb = model.encode([query], convert_to_numpy=True)
        faiss.normalize_L2(q_emb)
        q_emb = q_emb.astype('float32')
        
        k_search = min(top_k, len(id_map))
        distances, indices = index.search(q_emb, k_search)
        
        results = []
        for rank, (dist, idx) in enumerate(zip(distances[0], indices[0]), start=1):
            if idx >= 0 and idx < len(id_map):
                results.append((id_map[idx], float(dist), rank))
        return results

    def retrieve(
        self,
        query: str,
        scripture: str = "GITA",
        top_k: int = 5,
        dense_candidates: int = 50,
        sparse_candidates: int = 50,
        rrf_k: int = 60
    ) -> list[RetrievedCandidate]:
        """
        Hybrid Reciprocal Rank Fusion:
        RRF(d) = 1/(k + dense_rank) + 1/(k + sparse_rank)
        Hydrates full candidate record from SQLite.
        """
        sparse_results = self.retrieve_sparse(query, scripture, top_k=sparse_candidates)
        dense_results = self.retrieve_dense(query, scripture, top_k=dense_candidates)
        
        dense_map = {v_id: (score, rank) for v_id, score, rank in dense_results}
        sparse_map = {v_id: (score, rank) for v_id, score, rank in sparse_results}
        
        all_ids = set(dense_map.keys()) | set(sparse_map.keys())
        if not all_ids:
            return []
            
        scores = {}
        for v_id in all_ids:
            d_score, d_rank = dense_map.get(v_id, (0.0, 999))
            s_score, s_rank = sparse_map.get(v_id, (0.0, 999))
            
            rrf_d = 1.0 / (rrf_k + d_rank) if d_rank <= dense_candidates else 0.0
            rrf_s = 1.0 / (rrf_k + s_rank) if s_rank <= sparse_candidates else 0.0
            
            # Boost if found in both
            rrf_total = rrf_d + rrf_s
            scores[v_id] = (rrf_total, d_score, d_rank, s_score, s_rank)
            
        sorted_ids = sorted(scores.keys(), key=lambda x: scores[x][0], reverse=True)[:top_k]
        
        # Hydrate from scriptures.db
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        placeholders = ",".join("?" for _ in sorted_ids)
        rows = c.execute(
            f"SELECT * FROM verses WHERE id IN ({placeholders})",
            sorted_ids
        ).fetchall()
        conn.close()
        
        row_map = {r["id"]: r for r in rows}
        
        candidates = []
        for v_id in sorted_ids:
            if v_id not in row_map:
                continue
            r = row_map[v_id]
            rrf_total, d_score, d_rank, s_score, s_rank = scores[v_id]
            
            candidates.append(RetrievedCandidate(
                id=r["id"],
                scripture=r["scripture"],
                source_reference=r["source_reference"],
                sanskrit=r["sanskrit"],
                transliteration=r["transliteration"] or "",
                word_meaning=r["word_meaning"] or "",
                translation=r["translation"] or "",
                commentary=r["commentary"],
                source_status=r["source_status"],
                translation_status=r["translation_status"],
                data_status=r["data_status"],
                dense_cosine=d_score,
                dense_rank=d_rank,
                fts_bm25=s_score,
                fts_rank=s_rank,
                rrf_score=rrf_total
            ))
            
        return candidates
