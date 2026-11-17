/**
 * Dharmadesham API Service & Response Adapter
 *
 * Strictly preserves all existing FastAPI backend endpoints:
 * - GET  /api/chats
 * - GET  /api/chats/{chat_id}
 * - POST /api/chats
 * - POST /api/chat
 *
 * GROUNDING INTEGRITY RULE:
 * The adapter NEVER invents citation validity, grounding status, or verification
 * verdicts. Those fields are only populated if explicitly returned by the backend.
 */

const CHATS_URL = '/api/chats';
const CHAT_QUERY_URL = '/api/chat';

/**
 * Normalizes a backend chat message or response into the frontend display model
 * without fabricating any citation validity or grounding status.
 */
export function adaptBackendMessage(rawMsg, index = 0) {
  if (!rawMsg) return null;

  const base = {
    id: rawMsg.id || `msg_${index}_${Date.now()}`,
    role: rawMsg.role || 'bot',
    content: rawMsg.content || rawMsg.answer || '',
    timestamp:
      rawMsg.timestamp ||
      new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    isDemo: Boolean(rawMsg.isDemo),
    demoLabel: rawMsg.demoLabel || null,
    // Only present if backend explicitly returned Phase-1 structured fields:
    groundingStatus: rawMsg.grounding_status || rawMsg.groundingStatus || null,
    structured: rawMsg.structured || null
  };

  // If the backend returned a Phase-1 structured payload at top-level, map it cleanly
  // without inventing any unprovided fields.
  if (!base.structured && (rawMsg.primary_citation || rawMsg.practical_steps || rawMsg.answer_summary)) {
    base.structured = {
      summary: rawMsg.answer_summary || base.content,
      citation: rawMsg.primary_citation
        ? {
            sanskrit: rawMsg.primary_citation.sanskrit || '',
            reference: rawMsg.primary_citation.reference || '',
            translation: rawMsg.primary_citation.translation || '',
            fullContext: rawMsg.primary_citation.full_context || '',
            relatedVerses: Array.isArray(rawMsg.related_verses) ? rawMsg.related_verses : []
          }
        : null,
      applicationTitle:
        Array.isArray(rawMsg.practical_steps) && rawMsg.practical_steps.length > 0
          ? 'How to apply this today:'
          : null,
      applicationSteps: Array.isArray(rawMsg.practical_steps) ? rawMsg.practical_steps : []
    };
  }

  return base;
}

/**
 * Fetch saved chat sessions from GET /api/chats
 */
export async function fetchChatSessions() {
  const res = await fetch(CHATS_URL);
  if (!res.ok) {
    throw new Error(`Failed to fetch chats (${res.status})`);
  }
  return await res.json();
}

/**
 * Fetch message history for a specific chat session from GET /api/chats/{chat_id}
 */
export async function fetchChatMessages(chatId) {
  const res = await fetch(`${CHATS_URL}/${chatId}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch chat history (${res.status})`);
  }
  const data = await res.json();
  return Array.isArray(data) ? data.map((m, idx) => adaptBackendMessage(m, idx)) : [];
}

/**
 * Create a new chat session via POST /api/chats
 * Preserves `{ text_type: 'GITA' | 'RAMAYANA' | 'MAHABHARATA' }` contract.
 */
export async function createChatSession(textType = 'GITA') {
  const res = await fetch(CHATS_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text_type: textType })
  });
  if (!res.ok) {
    throw new Error(`Failed to create chat (${res.status})`);
  }
  return await res.json();
}

/**
 * Send a user query to POST /api/chat
 * Preserves `{ query, chat_id, text_type }` request and `{ answer }` response contract.
 */
export async function sendChatQuery({ query, chatId = null, textType = 'GITA' }) {
  const res = await fetch(CHAT_QUERY_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      chat_id: chatId,
      text_type: textType
    })
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch response from backend (${res.status})`);
  }
  const data = await res.json();
  return adaptBackendMessage({
    role: 'bot',
    content: data.answer,
    ...data
  });
}

