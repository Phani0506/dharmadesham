"""
Production Grounded RAG Service for Dharmadesham (Phase 1).
Implements:
1. Regex greeting bypass (zero Gemini calls)
2. Multi-turn anaphora/follow-up resolution (rule-based, standalone queries preserved, zero Gemini calls before Evidence Gate)
3. Scoped hybrid retrieval (Dense + Sparse BM25 + RRF)
4. Multi-dimensional Evidence Gate with calibrated thresholds:
   - word_gloss_only never qualifies for 'supported' (capped at 'limited_evidence')
   - Insufficient evidence abstains with zero Gemini calls
5. Single structured Gemini 2.5 Flash call when evidence allows
6. Strict citation validation:
   - Zero fallback to candidates[0] on empty/invalid citation IDs
   - Exact text hydration from canonical SQLite database
"""

import os
import re
import json
import sqlite3
import time
from pathlib import Path
from typing import Optional, List, Literal
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from google import genai

from retriever import HybridRetriever, RetrievedCandidate, ENGLISH_STOPWORDS, TOKEN_SPLIT_RE
from corpus_schema import DEFAULT_DB_PATH, to_ascii_iast

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")

# --- Pydantic Data Contracts ---

class CitationCard(BaseModel):
    id: str
    scripture: str
    source_reference: str
    sanskrit: str
    transliteration: str = ""
    translation: str = ""
    commentary: Optional[str] = None
    translator: str = ""
    translation_manifest_id: Optional[str] = None
    source_status: str
    translation_status: str
    data_status: str

class CandidateSummary(BaseModel):
    id: str
    source_reference: str
    dense_cosine: float
    fts_bm25: float
    rrf_score: float
    source_status: str
    translation_status: str
    data_status: str

class GroundedChatResponse(BaseModel):
    answer: str
    chat_id: str
    status: Literal["supported", "limited_evidence", "insufficient_evidence"]
    evidence_status: Literal["supported", "limited_evidence", "insufficient_evidence"]
    primary_citation: Optional[CitationCard] = None
    all_citations: List[CitationCard] = []
    key_learnings: List[str] = []
    evidence_synthesis: Optional[str] = None
    retrieved_candidates: List[CandidateSummary] = []

class GeminiGroundedOutput(BaseModel):
    answer: str = Field(description="Comprehensive and faithful answer derived strictly from provided scriptural evidence.")
    primary_verse_id: Optional[str] = Field(
        default=None,
        description="The single exact Verse ID from the candidate list that most directly supports the central claim of the answer. Leave null if no single verse directly answers the central claim."
    )
    selected_verse_ids: List[str] = Field(description="Exact IDs of candidate verses directly supporting the answer. Must be a subset of provided candidates.")
    key_learnings: List[str] = Field(description="2 to 4 concise, actionable takeaways or bullet points.")
    evidence_synthesis: str = Field(description="1-2 sentences summarizing how the scriptural evidence supports the conclusion.")

# --- Greeting Pattern ---
GREETING_PATTERN = re.compile(
    r"^\s*(hi|hello|hey|namaste|namaskar|namaskaram|pranam|pranaam|hari\s*om|jai\s*shree\s*krishna|jai\s*shri\s*ram|radhe\s*radhe)[\s!.,?]*$",
    re.IGNORECASE
)

# --- Follow-up Anaphora Pattern ---
ANAPHORA_PATTERN = re.compile(
    r"\b(he|him|his|she|her|it|its|they|them|their|this|that|these|those)\b",
    re.IGNORECASE
)
FOLLOW_UP_PHRASES = [
    "why", "how so", "what else", "explain that", "tell me more",
    "what happened next", "what did he do", "who was that", "can you elaborate",
    "explain this", "what does that mean"
]

class RagService:
    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        db_path: Path = DEFAULT_DB_PATH,
        gemini_client: Optional[genai.Client] = None
    ):
        self.db_path = db_path
        self.retriever = retriever or HybridRetriever(db_path=db_path)
        if gemini_client:
            self.client = gemini_client
        elif API_KEY and API_KEY != "YOUR_API_KEY_HERE":
            self.client = genai.Client(api_key=API_KEY)
        else:
            self.client = None
            
        self.model_fallbacks = [
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite-001"
        ]
        
        # Load calibrated thresholds if available, else defaults
        self.thresholds = self._load_thresholds()

    def _load_thresholds(self) -> dict:
        report_path = BACKEND_DIR / "eval" / "benchmark_report.json"
        if report_path.exists():
            try:
                with open(report_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "calibrated_thresholds" in data:
                        return data["calibrated_thresholds"]
            except Exception:
                pass
        return {
            "english_conceptual": {"dense_t_high": 0.45, "dense_t_low": 0.30, "rrf_t_high": 0.015, "rrf_t_low": 0.008},
            "sanskrit_iast_keyword": {"dense_t_high": 0.45, "dense_t_low": 0.28, "rrf_t_high": 0.015, "rrf_t_low": 0.008},
            "narrative_lookup": {"dense_t_high": 0.45, "dense_t_low": 0.30, "rrf_t_high": 0.015, "rrf_t_low": 0.008}
        }

    def detect_category(self, query: str) -> str:
        # Check for Sanskrit / Devanagari or IAST characters
        has_devanagari = any("\u0900" <= ch <= "\u097F" for ch in query)
        has_iast = any(ch in "āīūṛṝḷḹēōṃḥñṅṇṭḍśṣ" for ch in query.lower())
        if has_devanagari or has_iast:
            return "sanskrit_iast_keyword"
            
        narrative_tokens = {"who", "where", "battle", "war", "chariot", "killed", "curse", "birth", "arjuna", "krishna", "rama", "sita", "ravana", "sauti", "vyasa", "story", "went"}
        q_tokens = set(re.findall(r"\w+", query.lower()))
        if len(q_tokens & narrative_tokens) >= 2:
            return "narrative_lookup"
            
        return "english_conceptual"

    def expand_context_if_needed(self, query: str, chat_history: list[dict]) -> str:
        """
        Multi-turn anaphora resolution without LLM calls.
        Standalone queries (even short ones) are NEVER expanded.
        Only expands when explicit pronouns or follow-up phrases are detected.
        """
        if not chat_history:
            return query
            
        q_lower = query.strip().lower()
        
        # Check follow-up indicators
        has_pronoun = bool(ANAPHORA_PATTERN.search(q_lower))
        has_follow_up_phrase = any(phrase in q_lower for phrase in FOLLOW_UP_PHRASES)
        
        if not (has_pronoun or has_follow_up_phrase):
            # Standalone query: preserve as-is!
            return query
            
        # Extract last user query or topic
        prev_user_queries = [m["content"] for m in chat_history if m.get("role") == "user"]
        if not prev_user_queries:
            return query
            
        last_user_query = prev_user_queries[-1]
        # Clean topic from last user query
        clean_prev = re.sub(r"[^\w\s]", "", last_user_query).strip()
        
        return f"{query} (context: {clean_prev})"

    @staticmethod
    def _extract_content_tokens(text: str) -> set[str]:
        if not text:
            return set()
        tokens = set()
        for raw in TOKEN_SPLIT_RE.split(text):
            tok = raw.strip("._-").lower()
            if not tok or len(tok) <= 2:
                continue
            if tok in ENGLISH_STOPWORDS:
                continue
            tokens.add(tok)
            folded = to_ascii_iast(tok).strip("._-").lower()
            if folded and len(folded) > 2:
                tokens.add(folded)
        return tokens

    def _score_citation_relevance(
        self,
        citation: CitationCard,
        candidate: RetrievedCandidate,
        query: str,
        answer_text: str,
        is_explicit_primary: bool
    ) -> float:
        """
        Deterministic relevance scorer for selecting the best primary citation
        strictly from the validated, DB-hydrated subset.
        Never falls back to unvalidated candidates or dense-rank-only heuristics.
        """
        cit_blob = " ".join([
            citation.source_reference or "",
            citation.sanskrit or "",
            citation.transliteration or "",
            citation.translation or "",
        ])
        cit_tokens = self._extract_content_tokens(cit_blob)
        query_tokens = self._extract_content_tokens(query)
        # Central claim is typically stated in the opening paragraph of the answer
        first_para = answer_text.split("\n\n")[0] if answer_text else ""
        claim_tokens = self._extract_content_tokens(first_para) or self._extract_content_tokens(answer_text)

        query_overlap = (len(query_tokens & cit_tokens) / len(query_tokens)) if query_tokens else 0.0
        claim_overlap = (len(claim_tokens & cit_tokens) / len(claim_tokens)) if claim_tokens else 0.0

        # Check explicit verse ID or verse number mention in the answer text
        ans_lower = (answer_text or "").lower()
        first_para_lower = first_para.lower()
        short_num_match = re.search(r"(\d+\.\d+(?:\.\d+)?)$", citation.source_reference or "")
        short_num = short_num_match.group(1) if short_num_match else ""

        mentioned_in_first_para = (
            citation.id.lower() in first_para_lower
            or (short_num and short_num in first_para_lower)
        )
        mentioned_anywhere = (
            mentioned_in_first_para
            or citation.id.lower() in ans_lower
            or (short_num and short_num in ans_lower)
        )

        # Minimum relevance gate: must have either lexical overlap with query/claim,
        # explicit mention in the answer, or explicit primary designation with semantic support.
        has_grounding_link = (
            query_overlap > 0.0
            or claim_overlap >= 0.08
            or mentioned_anywhere
            or (is_explicit_primary and candidate.dense_cosine >= 0.25)
        )
        if not has_grounding_link:
            return 0.0

        score = 0.0
        score += 0.35 * query_overlap
        score += 0.30 * claim_overlap
        if mentioned_in_first_para:
            score += 0.25
        elif mentioned_anywhere:
            score += 0.12
        if is_explicit_primary:
            score += 0.20
        # Small tie-breaker from hybrid retrieval signal (never overrides relevance)
        score += 0.10 * min(max(candidate.dense_cosine, 0.0), 1.0)
        return round(score, 4)

    def validate_and_select_citations(
        self,
        selected_verse_ids: list[str],
        primary_verse_id: Optional[str],
        candidates: list[RetrievedCandidate],
        expected_scripture: str,
        query: str,
        answer_text: str
    ) -> tuple[Optional[CitationCard], list[CitationCard]]:
        """
        Enforces strict citation correctness:
        1. Belongs to the retrieved candidate subset AND matches active scripture scope.
        2. Exists in canonical scriptures.db (verified via hydration).
        3. Selects primary_citation using explicit relevance scoring against query + central claim.
        4. Never falls back to candidates[0]; returns (None, []) if no valid relevant citation exists.
        """
        cand_map = {
            c.id: c
            for c in candidates
            if c.scripture == expected_scripture
        }

        ordered_valid_ids: list[str] = []
        seen: set[str] = set()
        for vid in (selected_verse_ids or []):
            if vid in cand_map and vid not in seen:
                seen.add(vid)
                ordered_valid_ids.append(vid)

        if primary_verse_id and primary_verse_id in cand_map and primary_verse_id not in seen:
            seen.add(primary_verse_id)
            ordered_valid_ids.insert(0, primary_verse_id)

        if not ordered_valid_ids:
            return None, []

        hydrated = self.hydrate_citations(ordered_valid_ids)
        # Re-verify scripture scope directly against canonical DB rows
        scoped_hydrated = [c for c in hydrated if c.scripture == expected_scripture]
        if not scoped_hydrated:
            return None, []

        scored: list[tuple[float, CitationCard]] = []
        for cit in scoped_hydrated:
            cand = cand_map[cit.id]
            rel_score = self._score_citation_relevance(
                citation=cit,
                candidate=cand,
                query=query,
                answer_text=answer_text,
                is_explicit_primary=(primary_verse_id == cit.id)
            )
            scored.append((rel_score, cit))

        # Sort by relevance score descending while keeping only citations with > 0 relevance
        scored.sort(key=lambda pair: pair[0], reverse=True)
        best_score, best_citation = scored[0]

        if best_score <= 0.0:
            # Cannot establish a sufficiently relevant primary citation
            return None, []

        ordered_citations = [best_citation] + [
            cit for _, cit in scored[1:]
        ]
        return best_citation, ordered_citations

    def _is_verified_cleared_manifest(self, manifest_id: Optional[str]) -> bool:
        """
        Verifies that the linked provenance manifest in corpus_provenance_manifests
        is explicitly verified and redistribution-cleared.
        """
        if not manifest_id:
            return False
        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT verification_status, redistribution_cleared "
                "FROM corpus_provenance_manifests WHERE manifest_id = ?",
                (manifest_id,),
            ).fetchone()
            return bool(row and row[0] == "verified" and row[1] == 1)
        except sqlite3.OperationalError:
            return False
        finally:
            conn.close()

    def hydrate_citations(self, verse_ids: list[str]) -> list[CitationCard]:
        if not verse_ids:
            return []
            
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        placeholders = ",".join("?" for _ in verse_ids)
        rows = c.execute(f"SELECT * FROM verses WHERE id IN ({placeholders})", verse_ids).fetchall()
        conn.close()
        
        row_map = {r["id"]: r for r in rows}
        citations = []
        for vid in verse_ids:
            if vid in row_map:
                r = row_map[vid]
                r_keys = r.keys()
                citations.append(CitationCard(
                    id=r["id"],
                    scripture=r["scripture"],
                    source_reference=r["source_reference"],
                    sanskrit=r["sanskrit"],
                    transliteration=r["transliteration"] or "",
                    translation=r["translation"] or r["word_meaning"] or "",
                    commentary=r["commentary"],
                    translator=(r["translator"] or "") if "translator" in r_keys else "",
                    translation_manifest_id=r["translation_manifest_id"] if "translation_manifest_id" in r_keys else None,
                    source_status=r["source_status"],
                    translation_status=r["translation_status"],
                    data_status=r["data_status"]
                ))
        return citations

    def call_gemini_structured(self, prompt: str, system_instruction: str) -> Optional[GeminiGroundedOutput]:
        if not self.client:
            return None
            
        for model in self.model_fallbacks:
            try:
                cfg = genai.types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=GeminiGroundedOutput,
                    temperature=0.2,
                )
                response = self.client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=cfg,
                )
                if response.text:
                    data = json.loads(response.text)
                    return GeminiGroundedOutput(**data)
            except Exception as e:
                err = str(e)
                if "429" in err or "503" in err or "UNAVAILABLE" in err or "EXHAUSTED" in err:
                    time.sleep(1)
                    continue
                # If JSON parsing or schema error, attempt simple fallback
                print(f"Warning: Gemini call failed on {model}: {e}")
                continue
        return None

    def answer_query(
        self,
        query: str,
        chat_id: str,
        text_type: str = "GITA",
        chat_history: list[dict] = None
    ) -> GroundedChatResponse:
        chat_history = chat_history or []
        
        # 1. Greeting Check (Zero Gemini Calls)
        if GREETING_PATTERN.match(query.strip()):
            return GroundedChatResponse(
                answer="Namaste! I am Dharmadeva, your companion in exploring Sanatana Dharma through authentic scriptures. How may I guide your inquiry today?",
                chat_id=chat_id,
                status="supported",
                evidence_status="supported",
                primary_citation=None,
                all_citations=[],
                key_learnings=[],
                evidence_synthesis=None,
                retrieved_candidates=[]
            )
            
        # 2. Multi-turn Query Rewriting (Context Expansion without LLM)
        expanded_query = self.expand_context_if_needed(query, chat_history)
        
        # 3. Hybrid Retrieval
        candidates = self.retriever.retrieve(expanded_query, scripture=text_type, top_k=5)
        
        candidate_summaries = [
            CandidateSummary(
                id=c.id,
                source_reference=c.source_reference,
                dense_cosine=round(c.dense_cosine, 4),
                fts_bm25=round(c.fts_bm25, 4),
                rrf_score=round(c.rrf_score, 4),
                source_status=c.source_status,
                translation_status=c.translation_status,
                data_status=c.data_status
            )
            for c in candidates
        ]
        
        # 4. Multi-dimensional Evidence Gate
        cat = self.detect_category(query)
        cat_thresh = self.thresholds.get(cat, self.thresholds.get("english_conceptual", {}))
        dense_t_low = cat_thresh.get("dense_t_low", 0.30)
        dense_t_high = cat_thresh.get("dense_t_high", 0.45)
        rrf_t_low = cat_thresh.get("rrf_t_low", 0.008)
        rrf_t_high = cat_thresh.get("rrf_t_high", 0.015)
        
        # Check sufficiency:
        is_sufficient = False
        if candidates:
            top_c = candidates[0]
            has_good_dense = top_c.dense_cosine >= dense_t_low
            has_dual_match = (top_c.fts_rank <= 50 and top_c.dense_rank <= 50)
            has_strong_sparse = (top_c.fts_rank <= 3 and top_c.fts_bm25 < -5.0)
            if (has_good_dense and top_c.dense_cosine >= 0.25) or (has_dual_match and top_c.dense_cosine >= 0.20) or has_strong_sparse:
                is_sufficient = True

        if not is_sufficient:
            # INSUFFICIENT EVIDENCE -> ZERO GEMINI CALLS
            return GroundedChatResponse(
                answer=f"I could not find sufficient verified scriptural evidence in the {text_type.title()} to answer your question with certainty. In keeping with our sacred commitment to truth and authenticity, Dharmadesham does not provide unverified or fabricated answers.",
                chat_id=chat_id,
                status="insufficient_evidence",
                evidence_status="insufficient_evidence",
                primary_citation=None,
                all_citations=[],
                key_learnings=[],
                evidence_synthesis="No candidate verses met the calibrated confidence threshold.",
                retrieved_candidates=candidate_summaries
            )
            
        top_c = candidates[0]
        
        # Pre-LLM Status Qualification (provisional; final status is strictly bounded by primary_citation below)
        # Only verified_prose may qualify for 'supported'; local_prose_unverified, word_gloss_only,
        # unverified_aligned, and missing/sanskrit_only remain strictly capped at 'limited_evidence'.
        if top_c.translation_status == "verified_prose" and (
            top_c.dense_cosine >= dense_t_high or top_c.rrf_score >= rrf_t_high
        ):
            qualifying_status = "supported"
        else:
            qualifying_status = "limited_evidence"
            
        # 5. Gemini Structured Generation (only reached when evidence is verified sufficient)
        cand_ids = {c.id for c in candidates}
        prompt_evidence = "\n\n".join([
            f"[Verse ID: {c.id}]\nSource: {c.source_reference}\nSanskrit: {c.sanskrit}\nTransliteration: {c.transliteration}\nTranslation: {c.translation or c.word_meaning}\nStatus: {c.translation_status}"
            for c in candidates
        ])
        
        system_instruction = (
            "You are Dharmadeva, a revered and scholarly spiritual companion in Sanatana Dharma. "
            "You provide profound, insightful, yet practical guidance rooted strictly in verified sacred scriptures. "
            "CRITICAL INSTRUCTIONS:\n"
            "1. Base your answer strictly on the provided scriptural candidate verses. Do NOT fabricate, invent, or hallucinate citations.\n"
            "2. In selected_verse_ids, include ONLY the exact Verse IDs from the provided candidate list that directly support your explanation.\n"
            "3. Set primary_verse_id to the SINGLE exact Verse ID from selected_verse_ids that most directly answers the user's central question.\n"
            "4. If the translation is marked word_gloss_only or sanskrit_only, explain the verses carefully while acknowledging that a verified continuous prose translation is pending.\n"
            "5. Provide 2-4 actionable key learnings for modern life."
        )
        
        user_prompt = (
            f"User Question: {query}\n\n"
            f"Scriptural Candidates Retrieved from {text_type.title()}:\n{prompt_evidence}\n\n"
            f"Please synthesize a grounded response following the required JSON schema."
        )
        
        gemini_output = self.call_gemini_structured(user_prompt, system_instruction)
        
        # 6. Citation Validation & Hydration
        primary_citation = None
        all_citations = []
        final_status = "limited_evidence"
        cand_lookup = {c.id: c for c in candidates}
        
        if gemini_output:
            answer_text = gemini_output.answer
            key_learnings = gemini_output.key_learnings
            evidence_synthesis = gemini_output.evidence_synthesis
            primary_citation, all_citations = self.validate_and_select_citations(
                selected_verse_ids=gemini_output.selected_verse_ids,
                primary_verse_id=gemini_output.primary_verse_id,
                candidates=candidates,
                expected_scripture=text_type,
                query=expanded_query,
                answer_text=answer_text
            )
            # Final Evidence Gate Bounding: primary_citation cannot carry a stronger status than its own
            # translation_status, provenance manifest, and score support.
            if primary_citation is not None and primary_citation.translation_status == "verified_prose":
                primary_cand = cand_lookup.get(primary_citation.id)
                meets_high = bool(
                    primary_cand
                    and (primary_cand.dense_cosine >= dense_t_high or primary_cand.rrf_score >= rrf_t_high)
                )
                if meets_high and self._is_verified_cleared_manifest(primary_citation.translation_manifest_id):
                    final_status = "supported"
                else:
                    final_status = "limited_evidence"
            else:
                final_status = "limited_evidence"
        else:
            # Controlled fallback if Gemini is unavailable / offline (NO automatic candidates[0] citation)
            final_status = "limited_evidence"
            answer_text = (
                f"I retrieved candidate passages from the {text_type.title()}, but the synthesis service is currently unavailable. "
                f"Please try again shortly for a grounded explanation."
            )
            key_learnings = []
            evidence_synthesis = "Synthesis service unavailable; no verified primary citation assigned."
            primary_citation = None
            all_citations = []

        return GroundedChatResponse(
            answer=answer_text,
            chat_id=chat_id,
            status=final_status,
            evidence_status=final_status,
            primary_citation=primary_citation,
            all_citations=all_citations,
            key_learnings=key_learnings,
            evidence_synthesis=evidence_synthesis,
            retrieved_candidates=candidate_summaries
        )
