"""
Phase 1.5 Stabilization Regression Tests.
Covers:
- Fix 2: Fresh conversation chat_id persistence & Turn 2 follow-up context expansion via /api/chat
- Fix 3: FTS5 multi-word English conceptual retrieval, stopword filtering, safe escaping, citation lookup & scope isolation
- Fix 4: Primary citation relevance selection, subset & scripture-scope enforcement, no-relevance null, no offline candidates[0] fallback
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

import database
from retriever import HybridRetriever, RetrievedCandidate
from rag_service import RagService
from main import app

DB_PATH = BACKEND_DIR / "scriptures.db"


@pytest.fixture(scope="module")
def shared_retriever():
    return HybridRetriever(db_path=DB_PATH)


# --- FIX 2 REGRESSION TESTS ---

def test_phase15_fresh_chat_id_and_multiturn_followup():
    """
    Verify Turn 1 on a fresh chat returns a valid chat_id,
    and Turn 2 ('Explain that further.') using that same chat_id:
    - Does NOT create a new chat
    - Reads Turn 1 history from chats.db
    - Triggers deterministic anaphora expansion referencing Turn 1
    - Evaluates retrieval on the expanded contextual query
    """
    with TestClient(app) as client:
        mock_gemini = MagicMock()
        mock_resp_1 = MagicMock()
        mock_resp_1.text = (
            '{"answer": "Bhagavad Gita 6.35 explains that the restless mind can be controlled through practice (abhyasa) and detachment (vairagya).", '
            '"primary_verse_id": "GITA_06_035", '
            '"selected_verse_ids": ["GITA_06_035"], '
            '"key_learnings": ["Practice steadily", "Cultivate detachment"], '
            '"evidence_synthesis": "Gita 6.35 directly addresses mind control."}'
        )
        mock_resp_2 = MagicMock()
        mock_resp_2.text = (
            '{"answer": "Expanding on mind control, Gita 6.35 emphasizes repeated practice and dispassion to steady the turbulent mind.", '
            '"primary_verse_id": "GITA_06_035", '
            '"selected_verse_ids": ["GITA_06_035"], '
            '"key_learnings": ["Sustain daily practice"], '
            '"evidence_synthesis": "Follow-up grounded in Gita 6.35."}'
        )
        mock_gemini.models.generate_content.side_effect = [mock_resp_1, mock_resp_2]

        orig_client = app.state.rag_service.client
        app.state.rag_service.client = mock_gemini
        try:
            # Turn 1: fresh chat (chat_id omitted / None)
            r1 = client.post(
                "/api/chat",
                json={
                    "query": "What does the Bhagavad Gita say about controlling the restless mind?",
                    "chat_id": None,
                    "text_type": "GITA",
                },
            )
            assert r1.status_code == 200
            d1 = r1.json()
            chat_id = d1["chat_id"]
            assert isinstance(chat_id, str) and len(chat_id) > 0

            # Turn 2: follow-up using the exact same chat_id
            r2 = client.post(
                "/api/chat",
                json={
                    "query": "Explain that further.",
                    "chat_id": chat_id,
                    "text_type": "GITA",
                },
            )
            assert r2.status_code == 200
            d2 = r2.json()
            assert d2["chat_id"] == chat_id
            # Because Turn 1 history was retrieved and expanded, Turn 2 must NOT abstain as empty context
            assert d2["status"] != "insufficient_evidence"
            assert len(d2["retrieved_candidates"]) > 0

            # Verify chats.db stored all 4 messages (2 user + 2 bot) under the single chat_id
            hist = client.get(f"/api/chats/{chat_id}").json()
            assert len(hist) == 4
            assert hist[0]["role"] == "user"
            assert hist[2]["role"] == "user"
            assert hist[2]["content"] == "Explain that further."
            assert hist[3]["metadata"] is not None
        finally:
            app.state.rag_service.client = orig_client


# --- FIX 3 REGRESSION TESTS ---

def test_phase15_fts5_english_conceptual_and_citation_retrieval(shared_retriever):
    """
    Verify OR-based FTS5 BM25 retrieves relevant verses for multi-word English
    conceptual questions and exact verse citations (e.g. 2.47, 6.10).
    """
    res_mind = shared_retriever.retrieve_sparse(
        "What does the Bhagavad Gita say about controlling the restless mind?",
        scripture="GITA",
        top_k=10,
    )
    assert len(res_mind) > 0
    ids_mind = [r[0] for r in res_mind]
    # Relevant mind-control verses (Chapter 6) must appear in top 10 sparse results
    assert any(vid.startswith("GITA_06_") for vid in ids_mind), f"Expected Chapter 6 mind verse, got {ids_mind}"

    # Verify BM25 scores are ordered ascending (most negative = best match in SQLite FTS5)
    scores = [r[1] for r in res_mind]
    assert scores == sorted(scores)

    # Exact citation reference lookup
    res_ref = shared_retriever.retrieve_sparse("Bhagavad Gita 2.47", scripture="GITA", top_k=5)
    assert len(res_ref) > 0
    assert res_ref[0][0] == "GITA_02_047"


def test_phase15_fts5_stopwords_escaping_and_scope(shared_retriever):
    """
    Verify stopword-only queries, empty queries, and malformed FTS5 characters
    do not crash, and scripture scope is strictly enforced.
    """
    assert shared_retriever.build_fts5_query("") == ""
    assert shared_retriever.build_fts5_query("what is the of and in") == ""
    assert shared_retriever.retrieve_sparse("what is the of and in", scripture="GITA") == []

    # Malformed FTS5 syntax chars must be safely escaped without OperationalError
    malformed = '"""(((:::^^^*** mind AND OR NOT'
    expr = shared_retriever.build_fts5_query(malformed)
    assert '"mind"' in expr
    res = shared_retriever.retrieve_sparse(malformed, scripture="GITA", top_k=5)
    assert isinstance(res, list)

    # Strict scripture scope: Ramayana query inside GITA must never return RAM_* IDs
    scoped = shared_retriever.retrieve_sparse("Valmiki Narada Dandaka forest Rama", scripture="GITA", top_k=10)
    assert all(vid.startswith("GITA_") for vid, _, _ in scoped)


# --- FIX 4 REGRESSION TESTS ---

def test_phase15_primary_citation_relevance_selection(shared_retriever):
    """
    When multiple validated candidates are selected (e.g. GITA_06_010 and GITA_06_035),
    validate_and_select_citations must choose the verse that directly supports the
    central claim (GITA_06_035) rather than blindly taking candidates[0] (GITA_06_010).
    """
    rag = RagService(retriever=shared_retriever, db_path=DB_PATH)
    candidates = [
        RetrievedCandidate(
            id="GITA_06_010",
            scripture="GITA",
            source_reference="Bhagavad Gita 6.10",
            sanskrit="योगी युञ्जीत सततमात्मानं रहसि स्थितः।",
            translation="a yogi should remain engaged in meditation in seclusion",
            source_status="local_present_unverified",
            translation_status="word_gloss_only",
            data_status="unverified",
            dense_cosine=0.62,
            dense_rank=1,
            rrf_score=0.0164,
        ),
        RetrievedCandidate(
            id="GITA_06_035",
            scripture="GITA",
            source_reference="Bhagavad Gita 6.35",
            sanskrit="असंशयं महाबाहो मनो दुर्निग्रहं चलम्। अभ्यासेन तु कौन्तेय वैराग्येण च गृह्यते।।6.35।।",
            translation="undoubtedly the mind is restless and difficult to curb, but through practice and detachment it can be controlled",
            source_status="local_present_unverified",
            translation_status="word_gloss_only",
            data_status="unverified",
            dense_cosine=0.58,
            dense_rank=2,
            rrf_score=0.0161,
        ),
    ]

    answer = (
        "In Bhagavad Gita 6.35 (GITA_06_035), Krishna acknowledges that the mind is restless "
        "and difficult to curb, yet teaches that it can be controlled through steady practice "
        "(abhyasa) and detachment (vairagya).\n\n"
        "Gita 6.10 also recommends regular meditation."
    )

    primary, all_cits = rag.validate_and_select_citations(
        selected_verse_ids=["GITA_06_010", "GITA_06_035"],
        primary_verse_id="GITA_06_035",
        candidates=candidates,
        expected_scripture="GITA",
        query="how to control the restless mind through practice and detachment",
        answer_text=answer,
    )

    assert primary is not None
    assert primary.id == "GITA_06_035"
    assert [c.id for c in all_cits] == ["GITA_06_035", "GITA_06_010"]


def test_phase15_citation_scope_mismatch_and_no_fallback(shared_retriever):
    """
    Verify:
    - Cross-scripture verse IDs (RAM_* in GITA scope) are rejected -> primary_citation is None.
    - Completely unrelated answer text with zero overlap -> primary_citation is None.
    - Offline / unavailable Gemini (client=None) does NOT fall back to candidates[0].
    """
    rag = RagService(retriever=shared_retriever, db_path=DB_PATH, gemini_client=None)

    # 1. Scripture scope mismatch
    ram_cand = RetrievedCandidate(
        id="RAM_01_001_001",
        scripture="RAMAYANA",
        source_reference="Ramayana, Bala Kanda Sarga 1, Shloka 1",
        sanskrit="तपस्स्वाध्यायनिरतं",
        translation="Valmiki enquired of Narada",
        source_status="local_present_unverified",
        translation_status="local_prose_unverified",
        data_status="unverified",
        dense_cosine=0.70,
    )
    primary, all_cits = rag.validate_and_select_citations(
        selected_verse_ids=["RAM_01_001_001"],
        primary_verse_id="RAM_01_001_001",
        candidates=[ram_cand],
        expected_scripture="GITA",
        query="Valmiki and Narada",
        answer_text="Valmiki enquired of Narada.",
    )
    assert primary is None
    assert all_cits == []

    # 2. Unrelated answer with zero grounding link
    gita_cand = RetrievedCandidate(
        id="GITA_01_001",
        scripture="GITA",
        source_reference="Bhagavad Gita 1.1",
        sanskrit="धर्मक्षेत्रे कुरुक्षेत्रे",
        translation="assembled on the field of Kurukshetra",
        source_status="local_present_unverified",
        translation_status="word_gloss_only",
        data_status="unverified",
        dense_cosine=0.20,
    )
    primary_unrel, all_unrel = rag.validate_and_select_citations(
        selected_verse_ids=["GITA_01_001"],
        primary_verse_id=None,
        candidates=[gita_cand],
        expected_scripture="GITA",
        query="photosynthesis chlorophyll sunlight",
        answer_text="Plants convert sunlight into chemical energy via chlorophyll.",
    )
    assert primary_unrel is None
    assert all_unrel == []

    # 3. Gemini unavailable (client=None) -> NO automatic candidates[0] fallback
    rag.client = None
    offline_resp = rag.answer_query(
        query="performing prescribed duties without attachment to the results or fruits of action",
        chat_id="test_offline_no_fallback",
        text_type="GITA",
    )
    assert offline_resp.primary_citation is None
    assert offline_resp.all_citations == []
    assert offline_resp.status == "limited_evidence"



# --- API SCRIPTURE SCOPE SAFEGUARD REGRESSION TESTS ---

def test_api_scope_safeguard_same_scope_allowed():
    """A Gita conversation accepts subsequent Gita messages."""
    with TestClient(app) as client:
        c_res = client.post("/api/chats", json={"text_type": "GITA"})
        assert c_res.status_code == 200
        chat_id = c_res.json()["chat_id"]

        r = client.post(
            "/api/chat",
            json={"query": "Namaste", "chat_id": chat_id, "text_type": "GITA"},
        )
        assert r.status_code == 200
        assert r.json()["chat_id"] == chat_id
        msgs = client.get(f"/api/chats/{chat_id}").json()
        # Initial greeting + user Namaste + bot reply = 3
        assert len(msgs) == 3


def test_api_scope_safeguard_gita_rejects_ramayana_and_preserves_history():
    """
    A Gita conversation rejects a Ramayana request using the same chat_id (HTTP 409)
    and does NOT append the message or alter the stored scope.
    """
    with TestClient(app) as client:
        c_res = client.post("/api/chats", json={"text_type": "GITA"})
        chat_id = c_res.json()["chat_id"]
        before_msgs = client.get(f"/api/chats/{chat_id}").json()

        r = client.post(
            "/api/chat",
            json={"query": "Tell me about Valmiki", "chat_id": chat_id, "text_type": "RAMAYANA"},
        )
        assert r.status_code == 409
        assert "GITA" in r.json()["detail"]
        assert "RAMAYANA" in r.json()["detail"]

        # Verify history and stored scope are completely untouched
        after_msgs = client.get(f"/api/chats/{chat_id}").json()
        assert len(after_msgs) == len(before_msgs)
        assert database.get_chat(chat_id)["text_type"] == "GITA"


def test_api_scope_safeguard_ramayana_rejects_mahabharata_and_preserves_history():
    """
    A Ramayana conversation rejects a Mahabharata request using the same chat_id (HTTP 409)
    and does NOT append the message or alter the stored scope.
    """
    with TestClient(app) as client:
        c_res = client.post("/api/chats", json={"text_type": "RAMAYANA"})
        chat_id = c_res.json()["chat_id"]
        before_msgs = client.get(f"/api/chats/{chat_id}").json()

        r = client.post(
            "/api/chat",
            json={"query": "Who is Sauti?", "chat_id": chat_id, "text_type": "MAHABHARATA"},
        )
        assert r.status_code == 409
        assert "RAMAYANA" in r.json()["detail"]
        assert "MAHABHARATA" in r.json()["detail"]

        after_msgs = client.get(f"/api/chats/{chat_id}").json()
        assert len(after_msgs) == len(before_msgs)
        assert database.get_chat(chat_id)["text_type"] == "RAMAYANA"


def test_api_scope_safeguard_fresh_conversations_all_scriptures():
    """A fresh conversation (chat_id=None) can still be created for GITA, RAMAYANA, and MAHABHARATA."""
    with TestClient(app) as client:
        for scripture in ("GITA", "RAMAYANA", "MAHABHARATA"):
            r = client.post(
                "/api/chat",
                json={"query": "Namaste", "chat_id": None, "text_type": scripture},
            )
            assert r.status_code == 200
            chat_id = r.json()["chat_id"]
            stored = database.get_chat(chat_id)
            assert stored is not None
            assert stored["text_type"] == scripture
