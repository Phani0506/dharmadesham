"""
Unit and Integration Tests for Grounded RAG Pipeline (Phase 1, Tests 6-10).
Tests:
- Test 6: word_gloss_only never qualifies for 'supported' (capped at 'limited_evidence')
- Test 7: Insufficient evidence triggers polite abstention with ZERO Gemini calls
- Test 8: Multi-turn context: short standalone query preserved, follow-up expanded
- Test 9: Strict citation validation: zero fallback to candidates[0] on invalid/empty LLM citations
- Test 10: Strict scripture scoping & legacy chat history backward compatibility
"""

import os
import sys
import pytest
from unittest.mock import MagicMock
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

import database
from retriever import HybridRetriever, RetrievedCandidate
from rag_service import RagService, GroundedChatResponse, GeminiGroundedOutput

DB_PATH = BACKEND_DIR / "scriptures.db"

@pytest.fixture(scope="module")
def shared_retriever():
    return HybridRetriever(db_path=DB_PATH)

def test_test6_word_gloss_status_cap(shared_retriever):
    """
    Test 6: Gita verses (all marked word_gloss_only) must NEVER receive 'supported'.
    Must be capped at 'limited_evidence'.
    """
    mock_gemini = MagicMock()
    # Mock Gemini returning valid Gita verse ID
    mock_response = MagicMock()
    mock_response.text = '{"answer": "Gita explains Nishkama Karma.", "selected_verse_ids": ["GITA_02_047"], "key_learnings": ["Act without attachment"], "evidence_synthesis": "Found in Gita 2.47."}'
    mock_gemini.models.generate_content.return_value = mock_response
    
    rag_service = RagService(retriever=shared_retriever, db_path=DB_PATH, gemini_client=mock_gemini)
    
    # Query matching Gita 2.47
    resp = rag_service.answer_query(
        query="performing prescribed duties without attachment to the results or fruits of action",
        chat_id="test_chat_gloss",
        text_type="GITA"
    )
    
    assert resp.primary_citation is not None
    assert resp.primary_citation.id == "GITA_02_047"
    assert resp.primary_citation.translation_status == "word_gloss_only"
    # CRITICAL: Status must be capped at limited_evidence
    assert resp.status == "limited_evidence"
    assert resp.evidence_status == "limited_evidence"

def test_test7_insufficient_evidence_zero_gemini_calls(shared_retriever):
    """
    Test 7: Insufficient evidence queries must NEVER call Gemini.
    """
    mock_gemini = MagicMock()
    rag_service = RagService(retriever=shared_retriever, db_path=DB_PATH, gemini_client=mock_gemini)
    
    # Gibberish / out-of-scope query
    nonsense_query = "xyzqwk12345 quantum blockchain crypto arbitrage"
    resp = rag_service.answer_query(
        query=nonsense_query,
        chat_id="test_chat_insufficient",
        text_type="GITA"
    )
    
    assert resp.status == "insufficient_evidence"
    assert resp.evidence_status == "insufficient_evidence"
    assert resp.primary_citation is None
    assert resp.all_citations == []
    assert "could not find sufficient" in resp.answer.lower()
    
    # CRITICAL: Exactly ZERO calls to Gemini!
    mock_gemini.models.generate_content.assert_not_called()

def test_test8_anaphora_resolution_standalone_vs_followup(shared_retriever):
    """
    Test 8: Context expansion:
    - Short standalone queries (even < 6 words) are NOT expanded.
    - Follow-up questions with pronouns/anaphora ARE expanded.
    """
    rag_service = RagService(retriever=shared_retriever, db_path=DB_PATH)
    
    history = [
        {"role": "user", "content": "What is the nature of the mind in Bhagavad Gita?"},
        {"role": "bot", "content": "The Gita describes the mind as restless and difficult to curb."}
    ]
    
    # Case A: Short standalone query (no pronouns, no follow-up phrase)
    standalone_query = "What is karma?"
    expanded_a = rag_service.expand_context_if_needed(standalone_query, history)
    assert expanded_a == standalone_query, "Standalone query must NOT be mangled or expanded!"
    
    # Case B: Follow-up query with pronoun 'it'
    followup_query = "How can one control it?"
    expanded_b = rag_service.expand_context_if_needed(followup_query, history)
    assert expanded_b != followup_query
    assert "mind" in expanded_b.lower()
    
    # Case C: Standalone query with empty history
    expanded_c = rag_service.expand_context_if_needed("Explain sthitaprajna", [])
    assert expanded_c == "Explain sthitaprajna"

def test_test9_citation_validation_no_fallback(shared_retriever):
    """
    Test 9: Strict citation validation:
    When Gemini returns invalid or empty selected_verse_ids,
    the pipeline MUST NOT fall back to candidates[0].
    """
    mock_gemini = MagicMock()
    # Mock Gemini hallucinating a non-existent verse ID
    mock_response = MagicMock()
    mock_response.text = '{"answer": "Here is an explanation.", "selected_verse_ids": ["GITA_99_999_FABRICATED"], "key_learnings": ["Point 1"], "evidence_synthesis": "Summary."}'
    mock_gemini.models.generate_content.return_value = mock_response
    
    rag_service = RagService(retriever=shared_retriever, db_path=DB_PATH, gemini_client=mock_gemini)
    
    resp = rag_service.answer_query(
        query="karmany evadhikaras te",
        chat_id="test_chat_no_fallback",
        text_type="GITA"
    )
    
    # CRITICAL: Primary citation must be None! Zero fallback to candidates[0]!
    assert resp.primary_citation is None
    assert resp.all_citations == []
    assert resp.status == "limited_evidence"

def test_test10_scripture_scope_and_legacy_chat_history(shared_retriever):
    """
    Test 10:
    - Scripture scoping: queries in GITA text_type never return RAMAYANA or MAHABHARATA verses.
    - Legacy chat history compatibility: messages with NULL metadata_json return cleanly with metadata=None.
    """
    # Part A: Scripture scoping
    rag_service = RagService(retriever=shared_retriever, db_path=DB_PATH)
    candidates = rag_service.retriever.retrieve(
        query="Hanuman leaping across the ocean to Lanka",
        scripture="GITA",
        top_k=5
    )
    for c in candidates:
        assert c.scripture == "GITA", f"Cross-scripture leakage detected: {c.id} from {c.scripture}"
        
    # Part B: Legacy chat database backward compatibility
    database.init_db()
    test_chat_id = database.create_chat(title="Legacy Chat Test", text_type="GITA")
    
    # Insert legacy message directly without metadata
    conn = database.get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO messages (chat_id, role, content, metadata_json) VALUES (?, ?, ?, NULL)",
        (test_chat_id, "user", "Hello legacy oracle")
    )
    conn.commit()
    conn.close()
    
    messages = database.get_messages(test_chat_id)
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hello legacy oracle"
    assert messages[0]["metadata"] is None
    
    # Insert new Phase 1 message with metadata
    meta_payload = {"evidence_status": "supported", "citation_count": 1}
    database.add_message(test_chat_id, "bot", "Legacy message with Phase 1 metadata", metadata=meta_payload)
    
    messages_after = database.get_messages(test_chat_id)
    assert len(messages_after) == 2
    assert messages_after[1]["metadata"] == meta_payload
