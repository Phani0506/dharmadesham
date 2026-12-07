import React, { useState, useEffect, useRef } from 'react';
import './App.css';
import TopBar from './components/layout/TopBar';
import BottomNav from './components/layout/BottomNav';
import Toast from './components/common/Toast';
import HomeScreen from './screens/HomeScreen';
import ChatScreen from './screens/ChatScreen';
import KnowledgeScreen from './screens/KnowledgeScreen';
import VerifyScreen from './screens/VerifyScreen';
import SavedScreen from './screens/SavedScreen';
import {
  DEMO_CHAT_MESSAGES,
  INITIAL_SAVED_ITEMS
} from './data/mockData';
import { DEMO_CHAT_MESSAGES_TE } from './data/demoMockChat';
import { useLanguage } from './i18n/LanguageContext';
import {
  fetchChatSessions,
  fetchChatMessages,
  createChatSession,
  sendChatQuery
} from './services/api';

function App() {
  const { lang, t } = useLanguage();
  const [activeScreen, setActiveScreen] = useState('home'); // 'home' | 'chat' | 'knowledge' | 'verify' | 'saved'
  const [knowledgeSection, setKnowledgeSection] = useState('hub');
  const [messages, setMessages] = useState(() =>
    lang === 'te' ? DEMO_CHAT_MESSAGES_TE : DEMO_CHAT_MESSAGES
  );
  const [isLoading, setIsLoading] = useState(false);
  const [chatHistory, setChatHistory] = useState([]);
  const [currentChatId, setCurrentChatId] = useState(null);
  const currentChatIdRef = useRef(null);
  const [currentTextType, setCurrentTextType] = useState('GITA');

  const updateCurrentChatId = (id) => {
    currentChatIdRef.current = id;
    setCurrentChatId(id);
  };
  const [savedItems, setSavedItems] = useState(() => {
    try {
      const raw = localStorage.getItem('dd_saved_items');
      return raw ? JSON.parse(raw) : INITIAL_SAVED_ITEMS;
    } catch {
      return INITIAL_SAVED_ITEMS;
    }
  });
  const [toastMsg, setToastMsg] = useState('');
  const toastTimerRef = useRef(null);

  const showToast = (msg) => {
    setToastMsg(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToastMsg(''), 2200);
  };

  useEffect(() => {
    try {
      localStorage.setItem('dd_saved_items', JSON.stringify(savedItems));
    } catch {
      // Ignore storage quota errors
    }
  }, [savedItems]);

  // Load existing backend chat sessions on mount (preserving GET /api/chats)
  useEffect(() => {
    loadBackendChats();
  }, []);

  const loadBackendChats = async () => {
    try {
      const list = await fetchChatSessions();
      if (Array.isArray(list)) {
        setChatHistory(list);
      }
    } catch {
      // Backend may be offline during frontend-only preview; keep empty list silently
    }
  };

  const handleSelectChat = async (chatId) => {
    try {
      const historyMsgs = await fetchChatMessages(chatId);
      const chatInfo = chatHistory.find((c) => c.id === chatId);
      if (chatInfo?.text_type) {
        setCurrentTextType(chatInfo.text_type);
      }
      updateCurrentChatId(chatId);
      setMessages(historyMsgs);
      setActiveScreen('chat');
    } catch {
      showToast('Could not load backend chat session');
    }
  };

  // Keep initial reference demo thread synchronized when toggling EN <-> TE before starting a live chat
  useEffect(() => {
    if (!currentChatIdRef.current) {
      setMessages(lang === 'te' ? DEMO_CHAT_MESSAGES_TE : DEMO_CHAT_MESSAGES);
    }
  }, [lang]);

  const handleStartNewChat = async (textType = 'GITA') => {
    setCurrentTextType(textType);
    try {
      const data = await createChatSession(textType, lang);
      updateCurrentChatId(data.chat_id);
      const greeting =
        lang === 'te'
          ? textType === 'RAMAYANA'
            ? 'స్వాగతం జిజ్ఞాసువా. నేను ధర్మదేవ, పవిత్ర రామాయణం నుండి మాట్లాడుతున్నాను. శ్రీరాముని ఆదర్శాలు నేడు మీకు ఎలా మార్గదర్శనం చేయగలవు?'
            : textType === 'MAHABHARATA'
            ? 'జై శ్రీకృష్ణ. నేను ధర్మదేవ, మహాభారత ఇతిహాసం నుండి మీ సందేహాలను నివృత్తి చేయడానికి సిద్ధంగా ఉన్నాను.'
            : 'ఓ సత్యాన్వేషీ, నేను ధర్మదేవ, భగవద్గీత సహచరుడిని. మీ సందేహాలను అడగండి.'
          : textType === 'RAMAYANA'
          ? 'Welcome, seeker. I am an oracle of the Ramayana. How may its boundless wisdom guide you today?'
          : textType === 'MAHABHARATA'
          ? 'Jai Shri Krishna. I am here to illuminate the eternal wisdom of the Mahabharata. What seeks your heart today?'
          : 'O seeker of Truth, I am here to share the profound wisdom of the Bhagavad Gita. What queries burden your mind today?';
      setMessages([
        {
          id: `greeting_${Date.now()}`,
          role: 'bot',
          content: greeting,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          isDemo: false
        }
      ]);
      setActiveScreen('chat');
      loadBackendChats();
    } catch {
      // Graceful fallback if FastAPI backend is not running
      updateCurrentChatId(null);
      setMessages(DEMO_CHAT_MESSAGES);
      setActiveScreen('chat');
      showToast(`Switched context to ${textType} (Demo Preview Mode)`);
    }
  };

  const handleSendMessage = async (query) => {
    const activeChatId = currentChatIdRef.current;
    const userMsg = {
      id: `user_${Date.now()}`,
      role: 'user',
      content: query,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);

    try {
      const botMsg = await sendChatQuery({
        query,
        chatId: activeChatId,
        textType: currentTextType,
        lang
      });
      // Persist backend-assigned chat_id immediately for subsequent multi-turn messages
      if (botMsg?.chatId && botMsg.chatId !== currentChatIdRef.current) {
        updateCurrentChatId(botMsg.chatId);
      }
      setMessages((prev) => [...prev, botMsg]);
      loadBackendChats();
    } catch (err) {
      if (err?.status === 409 || err?.status === 400) {
        // Gracefully handle API scope conflict or validation error without faking offline status
        setMessages((prev) => prev.filter((m) => m.id !== userMsg.id));
        showToast(err.detail || 'Scripture scope mismatch — please start a new conversation.');
      } else {
        // Do NOT invent backend citations or verification verdicts when backend is unreachable
        setMessages((prev) => [
          ...prev,
          {
            id: `offline_${Date.now()}`,
            role: 'bot',
            isDemo: true,
            demoLabel: 'DEMO OFFLINE NOTICE — Backend Not Running',
            content:
              'The FastAPI backend (/api/chat) is currently offline or unreachable. Showing frontend preview mode — start the backend server on port 8005 for live RAG responses.',
            timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
          }
        ]);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleBookmarkItem = (item) => {
    setSavedItems((prev) => {
      const exists = prev.some((x) => x.id === item.id);
      if (exists) {
        return prev.filter((x) => x.id !== item.id);
      }
      return [item, ...prev];
    });
  };

  const handleToggleMessageBookmark = (msg) => {
    const item = {
      id: msg.id,
      type: msg.structured?.citation ? 'verse' : 'answer',
      isDemo: Boolean(msg.isDemo),
      demoLabel: msg.isDemo ? 'Sample Bookmark' : null,
      reference: msg.structured?.citation?.reference || `Dharmadeva (${currentTextType})`,
      sanskrit: msg.structured?.citation?.sanskrit || '',
      translation: msg.structured?.summary || msg.content,
      savedAt: 'Just now'
    };
    const alreadySaved = savedItems.some((x) => x.id === msg.id);
    handleBookmarkItem(item);
    showToast(alreadySaved ? t.removedFromSaved : t.savedToBookmarks);
  };

  const savedIds = new Set(savedItems.map((x) => x.id));

  const navigateTo = (screenId) => {
    if (screenId === 'knowledge') {
      setKnowledgeSection('hub');
    }
    setActiveScreen(screenId);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <main className="dd-shell">
      {activeScreen !== 'chat' && (
        <TopBar
          onProfileClick={() => {
            setActiveScreen('chat');
            showToast(t.profileHintToast);
          }}
          onNotificationsClick={() => showToast(t.notifWisdomToast)}
        />
      )}

      {activeScreen === 'home' && (
        <HomeScreen
          onOpenChat={() => navigateTo('chat')}
          onOpenKnowledge={(sec = 'hub') => {
            setKnowledgeSection(sec);
            setActiveScreen('knowledge');
            window.scrollTo({ top: 0, behavior: 'smooth' });
          }}
          onSelectTopic={(topic) => {
            setActiveScreen('chat');
            handleSendMessage(topic.sampleQuestion);
          }}
          onBookmarkItem={handleBookmarkItem}
          onShowToast={showToast}
        />
      )}

      {activeScreen === 'chat' && (
        <ChatScreen
          messages={messages}
          isLoading={isLoading}
          currentTextType={currentTextType}
          currentChatId={currentChatId}
          chatHistory={chatHistory}
          savedIds={savedIds}
          onSelectTextType={(type) => {
            if (type !== currentTextType) {
              setCurrentTextType(type);
              updateCurrentChatId(null);
              showToast(t.switchedScopeToast(type));
            }
          }}
          onSendMessage={handleSendMessage}
          onSelectChat={handleSelectChat}
          onStartNewChat={handleStartNewChat}
          onLoadDemoThread={() => {
            updateCurrentChatId(null);
            setMessages(DEMO_CHAT_MESSAGES);
            showToast('Loaded UI Reference Demo Thread (Gita 2.48)');
          }}
          onToggleBookmark={handleToggleMessageBookmark}
          onBack={() => navigateTo('home')}
          onShowToast={showToast}
        />
      )}

      {activeScreen === 'knowledge' && (
        <KnowledgeScreen
          key={knowledgeSection}
          initialSection={knowledgeSection}
          onOpenVerify={() => navigateTo('verify')}
          onStartScriptureChat={(scriptureId) => {
            handleStartNewChat(scriptureId);
          }}
          onBookmarkItem={handleBookmarkItem}
          onShowToast={showToast}
        />
      )}

      {activeScreen === 'verify' && (
        <VerifyScreen
          onBack={() => navigateTo('knowledge')}
          onBookmarkItem={handleBookmarkItem}
          onShowToast={showToast}
        />
      )}

      {activeScreen === 'saved' && (
        <SavedScreen
          savedItems={savedItems}
          onRemoveSaved={(id) => {
            setSavedItems((prev) => prev.filter((x) => x.id !== id));
            showToast('Removed item from Saved');
          }}
        />
      )}

      <BottomNav activeScreen={activeScreen} onNavigate={navigateTo} />
      <Toast message={toastMsg} />
    </main>
  );
}

export default App;
