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

import {
  demoFetchChatSessions,
  demoFetchChatMessages,
  demoCreateChatSession,
  demoSendChatQuery
} from '../data/demoMockChat';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
export const IS_DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true';

const CHATS_URL = `${API_BASE_URL}/api/chats`;
const CHAT_QUERY_URL = `${API_BASE_URL}/api/chat`;

function buildProvenanceLabels(rawCitation) {
  const translator = (rawCitation.translator || '').trim();
  const tStatus = rawCitation.translation_status || null;
  const sStatus = rawCitation.source_status || null;

  let translationProvenanceLabel = null;
  if (tStatus === 'verified_prose') {
    translationProvenanceLabel = translator
      ? `Verified English translation — ${translator}`
      : 'Verified English translation';
  } else if (tStatus === 'local_prose_unverified') {
    translationProvenanceLabel = 'Unverified local translation';
  } else if (tStatus === 'word_gloss_only') {
    translationProvenanceLabel = 'Word-by-word gloss only (prose unverified)';
  } else if (tStatus === 'unverified_aligned') {
    translationProvenanceLabel = 'Unreviewed candidate translation';
  } else if (tStatus === 'missing') {
    translationProvenanceLabel = 'Sanskrit text only (no English translation)';
  }

  let sanskritProvenanceLabel = null;
  if (sStatus === 'edition_verified') {
    sanskritProvenanceLabel = 'Sanskrit edition verified';
  } else if (sStatus === 'local_present_unverified' || sStatus === 'unverified') {
    sanskritProvenanceLabel = 'Sanskrit text: local corpus (edition unverified)';
  }

  return { translationProvenanceLabel, sanskritProvenanceLabel };
}

/**
 * Normalize a single citation object from either backend Phase-1 schema
 * (`source_reference`) or frontend/legacy schema (`reference`).
 */
function normalizeCitation(rawCitation, fallbackFullContext = '', relatedVerses = []) {
  if (!rawCitation) return null;
  const { translationProvenanceLabel, sanskritProvenanceLabel } = buildProvenanceLabels(rawCitation);
  return {
    id: rawCitation.id || null,
    scripture: rawCitation.scripture || null,
    sanskrit: rawCitation.sanskrit || '',
    transliteration: rawCitation.transliteration || '',
    reference: rawCitation.source_reference || rawCitation.reference || '',
    translation: rawCitation.translation || '',
    translator: rawCitation.translator || '',
    translationManifestId: rawCitation.translation_manifest_id || null,
    sourceStatus: rawCitation.source_status || null,
    translationStatus: rawCitation.translation_status || null,
    dataStatus: rawCitation.data_status || null,
    translationProvenanceLabel,
    sanskritProvenanceLabel,
    fullContext: rawCitation.full_context || rawCitation.commentary || fallbackFullContext || '',
    relatedVerses
  };
}

/**
 * Normalizes a backend chat message or response into the frontend display model
 * without fabricating any citation validity or grounding status.
 * Supports:
 * - Direct POST /api/chat Phase-1 responses (top-level fields)
 * - Persisted GET /api/chats/{chat_id} Phase-1 messages (nested `metadata`)
 * - Legacy GET /api/chats/{chat_id} messages (`metadata === null`)
 */
export function adaptBackendMessage(rawMsg, index = 0) {
  if (!rawMsg) return null;

  // Unwrap persisted Phase-1 metadata if present (GET /api/chats/{chat_id})
  const meta = rawMsg.metadata && typeof rawMsg.metadata === 'object' ? rawMsg.metadata : null;
  const payload = meta ? { ...meta, ...rawMsg } : rawMsg;

  const groundingStatus =
    payload.evidence_status ||
    payload.grounding_status ||
    payload.groundingStatus ||
    payload.status ||
    null;

  const practicalSteps = Array.isArray(payload.key_learnings)
    ? payload.key_learnings
    : Array.isArray(payload.practical_steps)
    ? payload.practical_steps
    : [];

  const primaryRaw = payload.primary_citation || null;
  const allCitationsRaw = Array.isArray(payload.all_citations) ? payload.all_citations : [];
  const relatedRaw = Array.isArray(payload.related_verses)
    ? payload.related_verses
    : allCitationsRaw.filter((c) => c && (!primaryRaw || c.id !== primaryRaw.id));

  const normalizedRelated = relatedRaw
    .map((rel) => normalizeCitation(rel))
    .filter(Boolean);

  const normalizedPrimary = normalizeCitation(
    primaryRaw,
    payload.evidence_synthesis || '',
    normalizedRelated
  );

  const base = {
    id: rawMsg.id || `msg_${index}_${Date.now()}`,
    chatId: rawMsg.chat_id || null,
    role: rawMsg.role || 'bot',
    content: rawMsg.content || rawMsg.answer || '',
    timestamp:
      rawMsg.timestamp ||
      rawMsg.created_at ||
      new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    isDemo: Boolean(rawMsg.isDemo),
    demoLabel: rawMsg.demoLabel || null,
    // Only present if backend explicitly returned Phase-1 structured fields:
    groundingStatus,
    structured: rawMsg.structured || null
  };

  // If the backend returned a Phase-1 structured payload (directly or via metadata),
  // map it cleanly without inventing any unprovided fields.
  if (
    !base.structured &&
    (normalizedPrimary || practicalSteps.length > 0 || payload.answer_summary)
  ) {
    base.structured = {
      summary: payload.answer_summary || base.content,
      citation: normalizedPrimary,
      allCitations: allCitationsRaw.map((c) => normalizeCitation(c)).filter(Boolean),
      evidenceSynthesis: payload.evidence_synthesis || null,
      applicationTitle: practicalSteps.length > 0 ? 'How to apply this today:' : null,
      applicationSteps: practicalSteps
    };
  }

  return base;
}

/**
 * Fetch saved chat sessions from GET /api/chats
 */
export async function fetchChatSessions() {
  if (IS_DEMO_MODE) {
    return await demoFetchChatSessions();
  }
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
  if (IS_DEMO_MODE) {
    const data = await demoFetchChatMessages(chatId);
    return Array.isArray(data) ? data.map((m, idx) => adaptBackendMessage(m, idx)) : [];
  }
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
export async function createChatSession(textType = 'GITA', lang = 'en') {
  if (IS_DEMO_MODE) {
    return await demoCreateChatSession(textType, lang);
  }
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
export async function sendChatQuery({ query, chatId = null, textType = 'GITA', lang = 'en' }) {
  if (IS_DEMO_MODE) {
    const data = await demoSendChatQuery({ query, chatId, textType, lang });
    return adaptBackendMessage({
      role: 'bot',
      content: data.answer,
      ...data
    });
  }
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
    let detail = null;
    try {
      const errBody = await res.json();
      detail = errBody?.detail || null;
    } catch {
      // Non-JSON error body
    }
    const err = new Error(detail || `Failed to fetch response from backend (${res.status})`);
    err.status = res.status;
    err.detail = detail;
    throw err;
  }
  const data = await res.json();
  return adaptBackendMessage({
    role: 'bot',
    content: data.answer,
    ...data
  });
}

