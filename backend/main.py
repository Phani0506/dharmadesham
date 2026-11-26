from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from pathlib import Path

import database
from retriever import HybridRetriever
from rag_service import RagService, GroundedChatResponse, CitationCard, CandidateSummary

BACKEND_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize SQLite database
    database.init_db()
    
    # Initialize Hybrid Retriever & RAG Service once
    db_path = BACKEND_DIR / "scriptures.db"
    retriever = HybridRetriever(db_path=db_path)
    rag_service = RagService(retriever=retriever, db_path=db_path)
    
    app.state.retriever = retriever
    app.state.rag_service = rag_service
    yield

app = FastAPI(title="Dharmadesham AI Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    query: str
    chat_id: Optional[str] = None
    text_type: str = "GITA"

class CreateChatRequest(BaseModel):
    text_type: str = "GITA"

@app.post("/api/chats")
async def create_chat_endpoint(req: CreateChatRequest = None):
    text_type = req.text_type if req else "GITA"
    chat_id = database.create_chat("New Chat", text_type)
    
    if text_type == "RAMAYANA":
        greeting = "Welcome, seeker. I am Dharmadeva, speaking from the sacred Ramayana. How may the virtues of Sri Rama guide your path today?"
    elif text_type == "MAHABHARATA":
        greeting = "Jai Shri Krishna. I am Dharmadeva, speaking from the vast epic Mahabharata. What dilemma or inquiry of dharma seeks illumination today?"
    else:
        greeting = "O seeker of Truth, I am Dharmadeva, companion of the Bhagavad Gita. What queries of duty, mind, and wisdom burden your heart today?"
        
    database.add_message(chat_id, "bot", greeting)
    return {"chat_id": chat_id, "text_type": text_type}

@app.get("/api/chats")
async def get_chats_endpoint():
    return database.get_chats()

@app.get("/api/chats/{chat_id}")
async def get_chat_history_endpoint(chat_id: str):
    return database.get_messages(chat_id)

@app.post("/api/chat", response_model=GroundedChatResponse)
async def chat_endpoint(request: ChatRequest):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    incoming_scope = (request.text_type or "GITA").strip().upper()
    chat_id = request.chat_id

    if chat_id:
        existing_chat = database.get_chat(chat_id)
        if existing_chat is not None:
            stored_scope = (existing_chat.get("text_type") or "GITA").strip().upper()
            if stored_scope != incoming_scope:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Scripture scope mismatch: conversation '{chat_id}' is scoped to "
                        f"{stored_scope} and cannot accept {incoming_scope} messages. "
                        f"Please start a new {incoming_scope} conversation."
                    )
                )
    else:
        chat_id = database.create_chat("New Chat", incoming_scope)
        
    # Get previous chat history for multi-turn context
    chat_history = database.get_messages(chat_id)
    
    # Save user message
    database.add_message(chat_id, "user", request.query)
    
    # Answer via Grounded RagService
    try:
        rag_service: RagService = app.state.rag_service
        response: GroundedChatResponse = rag_service.answer_query(
            query=request.query,
            chat_id=chat_id,
            text_type=incoming_scope,
            chat_history=chat_history
        )
        
        # Save bot response with grounding metadata
        meta = response.model_dump(exclude={"chat_id"})
        database.add_message(chat_id, "bot", response.answer, metadata=meta)
        
        return response
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "quota" in error_msg.lower() or "503" in error_msg:
            answer = "Dharmadeva is currently receiving high volumes of inquiries (API rate limit). Please pause a moment and try again."
        else:
            answer = f"An unexpected disturbance occurred while consulting the sacred texts: {error_msg}"
            
        fallback_resp = GroundedChatResponse(
            answer=answer,
            chat_id=chat_id,
            status="insufficient_evidence",
            evidence_status="insufficient_evidence",
            primary_citation=None,
            all_citations=[],
            key_learnings=[],
            evidence_synthesis="Execution interrupted by service exception.",
            retrieved_candidates=[]
        )
        database.add_message(chat_id, "bot", fallback_resp.answer, metadata=fallback_resp.model_dump(exclude={"chat_id"}))
        return fallback_resp

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8005, reload=True)
