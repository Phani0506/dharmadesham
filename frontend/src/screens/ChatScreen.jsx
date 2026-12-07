import React, { useState, useRef, useEffect } from 'react';
import { Plus, Mic, ArrowUp, Loader2 } from 'lucide-react';
import ChatHeader from '../components/chat/ChatHeader';
import StructuredBotMessage from '../components/chat/StructuredBotMessage';
import VerseContextModal from '../components/chat/VerseContextModal';
import ChatHistoryDrawer from '../components/chat/ChatHistoryDrawer';
import { SUGGESTED_QUESTIONS } from '../data/mockData';
import { DEMO_STARTER_PROMPTS, DEMO_STARTER_PROMPTS_TE } from '../data/demoMockChat';
import { useLanguage } from '../i18n/LanguageContext';

export default function ChatScreen({
  messages,
  isLoading,
  currentTextType,
  currentChatId,
  chatHistory,
  savedIds,
  onSelectTextType,
  onSendMessage,
  onSelectChat,
  onStartNewChat,
  onLoadDemoThread,
  onToggleBookmark,
  onBack,
  onShowToast
}) {
  const { lang, t } = useLanguage();
  const [inputValue, setInputValue] = useState('');
  const [contextModal, setContextModal] = useState(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const feedEndRef = useRef(null);
  const starterPrompts =
    lang === 'te'
      ? DEMO_STARTER_PROMPTS_TE[currentTextType] || DEMO_STARTER_PROMPTS_TE.GITA
      : DEMO_STARTER_PROMPTS[currentTextType] || SUGGESTED_QUESTIONS;

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [messages, isLoading]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!inputValue.trim() || isLoading) return;
    onSendMessage(inputValue.trim());
    setInputValue('');
  };

  return (
    <section className="dd-chat-screen" aria-label="Chat with Dharmadeva">
      <ChatHeader
        currentTextType={currentTextType}
        onSelectTextType={onSelectTextType}
        onBack={onBack}
        onOpenHistoryDrawer={() => setIsDrawerOpen(true)}
      />

      {/* Conversation Message Feed */}
      <div className="dd-chat-feed">
        {messages.map((msg, idx) =>
          msg.role === 'user' ? (
            <div key={msg.id || idx} className="dd-msg-user">
              <div className="dd-msg-user-bubble">{msg.content}</div>
              {msg.timestamp && <span className="dd-msg-time">{msg.timestamp}</span>}
            </div>
          ) : (
            <StructuredBotMessage
              key={msg.id || idx}
              message={msg}
              isSaved={savedIds.has(msg.id)}
              onOpenContextModal={(citation, mode, isDemo) =>
                setContextModal({ citation, mode, isDemo })
              }
              onToggleBookmark={onToggleBookmark}
            />
          )
        )}

        {isLoading && (
          <div className="dd-msg-bot">
            <div className="dd-bot-lotus-badge">
              <Loader2 size={15} className="animate-spin" />
            </div>
            <div className="dd-bot-body" style={{ paddingTop: 4, color: 'var(--muted)' }}>
              {t.consultingScriptures}
            </div>
          </div>
        )}

        {/* Quick Suggested Prompts Drawer when '+' is clicked */}
        {showSuggestions && (
          <div className="dd-wisdom-card" style={{ marginTop: 4 }}>
            <b style={{ fontSize: 13, marginBottom: 6 }}>{t.suggestedQuestions}</b>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              {starterPrompts.map((q, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => {
                    setShowSuggestions(false);
                    onSendMessage(q);
                  }}
                  style={{
                    textAlign: 'left',
                    fontSize: 11.5,
                    color: '#71300f',
                    padding: '6px 8px',
                    borderRadius: 8,
                    background: 'rgba(255, 250, 243, 0.85)',
                    border: '1px solid #e6cdb2'
                  }}
                >
                  • {q}
                </button>
              ))}
            </div>
          </div>
        )}

        <div ref={feedEndRef} />
      </div>

      {/* Follow-up Input Composer (Matching Screen 2 Bottom Bar) */}
      <form className="dd-chat-composer" onSubmit={handleSubmit}>
        <button
          type="button"
          className="dd-plus-btn"
          aria-label="Toggle suggested prompts"
          onClick={() => setShowSuggestions((prev) => !prev)}
        >
          <Plus size={18} />
        </button>

        <div className="dd-composer-pill">
          <input
            type="text"
            placeholder={t.askFollowUp}
            aria-label={t.askFollowUp}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            disabled={isLoading}
          />
          <button
            type="button"
            aria-label="Voice input placeholder"
            onClick={() => onShowToast(t.voiceComingSoon)}
            style={{ color: '#6b4c35', display: 'inline-flex', alignItems: 'center' }}
          >
            <Mic size={16} />
          </button>
        </div>

        <button
          type="submit"
          className="dd-send-circle"
          aria-label="Send message"
          disabled={!inputValue.trim() || isLoading}
        >
          <ArrowUp size={18} strokeWidth={2.5} />
        </button>
      </form>

      {/* Verse Context / Related Verses Modal */}
      <VerseContextModal
        modalData={contextModal}
        onClose={() => setContextModal(null)}
      />

      {/* Chat History & New Session Drawer */}
      <ChatHistoryDrawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
        chatHistory={chatHistory}
        currentChatId={currentChatId}
        onSelectChat={(id) => {
          setIsDrawerOpen(false);
          onSelectChat(id);
        }}
        onStartNewChat={(type) => {
          setIsDrawerOpen(false);
          onStartNewChat(type);
        }}
        onLoadDemoThread={() => {
          setIsDrawerOpen(false);
          onLoadDemoThread();
        }}
      />
    </section>
  );
}

