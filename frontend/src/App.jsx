import React, { useState, useRef, useEffect } from 'react';
import { ArrowRight, Send, ChevronLeft, Loader2, Menu, X, MessageSquare } from 'lucide-react';
import './App.css';

const API_URL = '/api/chat'; // Proxied to backend via Vite

const renderCategoryIcon = (id) => {
  switch (id) {
    case 'vedas':
      return (
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="gold-glow">
          <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1-2.5-2.5Z" />
          <path d="M6 6h10" />
          <path d="M6 10h10" />
          <path d="M6 14h10" />
        </svg>
      );
    case 'smritis':
      return (
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="gold-glow">
          <path d="M12 17c-2-2-4-2.5-5-1s-1.5 3.5 1.5 4.5" />
          <path d="M12 17c-3-1-5.5-1-6.5.5s-.5 3.5 2.5 4" />
          <path d="M12 17c2-2 4-2.5 5-1s1.5 3.5-1.5 4.5" />
          <path d="M12 17c3-1 5.5-1 6.5.5s.5 3.5-2.5 4" />
          <path d="M12 6c-1.5 3-3 6-3 8.5s1.5 3.5 3 4.5c1.5-1 3-2 3-4.5S13.5 9 12 6Z" fill="#fbbf24" fillOpacity="0.1" />
          <path d="M7 14c-1.5-1.5-3-.5-3.5 1.5s1.5 3.5 3.5 3.5" />
          <path d="M17 14c1.5-1.5 3-.5 3.5 1.5s-1.5 3.5-3.5 3.5" />
        </svg>
      );
    case 'puranas':
      return (
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="gold-glow">
          <path d="M8 21h12a2 2 0 0 0 2-2v-2H10v2a2 2 0 0 1-2 2Z" />
          <path d="M18 3H6a2 2 0 0 0-2 2v2h12V5a2 2 0 0 1 2-2Z" />
          <path d="M4 7v10a4 4 0 0 0 4 4h10V5H8a4 4 0 0 0-4 4Z" />
          <path d="M8 9h6" />
          <path d="M8 13h6" />
          <path d="M8 17h4" />
        </svg>
      );
    case 'rishis':
      return (
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="gold-glow">
          <path d="M12 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z" fill="#fbbf24" fillOpacity="0.1" />
          <path d="M12 4V2" />
          <path d="M11 2h2" />
          <path d="M6 19c0-3.5 2.5-6 6-6s6 2.5 6 6" />
          <path d="M9 19c.5-1.5 1.5-2 3-2s2.5.5 3 2" />
          <path d="M8 21h8a2 2 0 0 0 2-2v-1H6v1a2 2 0 0 0 2 2Z" />
          <path d="M10 9c0 1.5 1 3 2 3s2-1.5 2-3v-1H10v1Z" />
        </svg>
      );
    case 'shastras':
      return (
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="gold-glow">
          <path d="M14 2H6a2 2 0 0 0-2 2v16c0 1.1.9 2 2 2h12a2 2 0 0 0 2-2V8l-6-6Z" />
          <path d="M14 3v5h5" />
          <path d="M16 13H8" />
          <path d="M16 17H8" />
          <path d="M10 9H8" />
        </svg>
      );
    case 'bhagavadpadas':
      return (
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="gold-glow">
          <path d="M10.5 7.5C10 5.5 8 4 6 4S2 5.5 2 7.5s2 4 4.5 4.5M6.5 12c-2.5.5-4 2-4 4s1.5 4 4 4 4.5-2 5.5-4.5M12 15.5c2 1.5 4.5 1.5 6-.5M12.5 11c2.5-2.5 4.5-3.5 6.5-1s-1.5 4.5-4.5 4.5" />
          <path d="M16 5.5c1.5-1 3.5-1 4.5.5" />
          <circle cx="21" cy="4" r="0.75" fill="#fbbf24" />
        </svg>
      );
    default:
      return null;
  }
};

function App() {
  const [currentView, setCurrentView] = useState('LANDING'); // LANDING, SUBMENU, CHAT
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [chatHistory, setChatHistory] = useState([]);
  const [currentChatId, setCurrentChatId] = useState(null);
  const [currentTextType, setCurrentTextType] = useState('GITA');
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const messagesEndRef = useRef(null);

  const categories = [
    { id: 'vedas', name: 'Vedas', disabled: true },
    { id: 'smritis', name: 'Smritis', disabled: false },
    { id: 'puranas', name: 'Puranas', disabled: true },
    { id: 'rishis', name: 'Rishis', disabled: true },
    { id: 'shastras', name: 'Shastras', disabled: true },
    { id: 'bhagavadpadas', name: 'Bhagavadpadas', disabled: true },
  ];

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  useEffect(() => {
    fetchChats();
  }, []);

  const fetchChats = async () => {
    try {
      const res = await fetch('/api/chats');
      if (res.ok) {
        const data = await res.json();
        setChatHistory(data);
      }
    } catch (e) {
      console.error('Failed to load chats', e);
    }
  };

  const handleLoadChat = async (chatId) => {
    try {
      const res = await fetch(`/api/chats/${chatId}`);
      if (res.ok) {
        const data = await res.json();
        const chatInfo = chatHistory.find(c => c.id === chatId);
        if (chatInfo && chatInfo.text_type) {
          setCurrentTextType(chatInfo.text_type);
        }
        setCurrentChatId(chatId);
        setMessages(data);
        setCurrentView('CHAT');
        setIsSidebarOpen(false);
      }
    } catch (e) {
      console.error('Failed to load chat history', e);
    }
  };

  const handleCategoryClick = (category) => {
    if (category.disabled) return;
    if (category.id === 'smritis') {
      setCurrentView('SUBMENU');
    }
  };

  const handleTextClick = async (textType) => {
    setIsSidebarOpen(false);
    setCurrentTextType(textType);
    try {
      const res = await fetch('/api/chats', { 
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text_type: textType }),
      });
      if (res.ok) {
        const data = await res.json();
        setCurrentChatId(data.chat_id);
        const greeting = textType === 'RAMAYANA' 
          ? 'Welcome, seeker. I am an oracle of the Ramayana. How may its boundless wisdom guide you today?'
          : textType === 'MAHABHARATA'
          ? 'Jai Shri Krishna. I am here to illuminate the eternal wisdom of the Mahabharata. What seeks your heart today?'
          : 'O seeker of Truth, I am here to share the profound wisdom of the Bhagavad Gita. What queries burden your mind today?';
        setMessages([{ role: 'bot', content: greeting }]);
        setCurrentView('CHAT');
        fetchChats();
      }
    } catch (e) {
      console.error('Failed to start a new chat', e);
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!inputValue.trim() || isLoading) return;

    const query = inputValue.trim();
    setMessages((prev) => [...prev, { role: 'user', content: query }]);
    setInputValue('');
    setIsLoading(true);

    try {
      const response = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query, chat_id: currentChatId, text_type: currentTextType }),
      });

      if (!response.ok) {
        throw new Error('Failed to fetch response from the Oracle.');
      }

      const data = await response.json();
      setMessages((prev) => [...prev, { role: 'bot', content: data.answer }]);
      
      // Refresh history to update title
      if (messages.length <= 2) {
        fetchChats();
      }
    } catch (error) {
      setMessages((prev) => [...prev, { role: 'bot', content: 'An error occurred while consulting the ancient texts: ' + error.message }]);
    } finally {
      setIsLoading(false);
    }
  };

  let bgImage = '/bg.jpg';
  if (currentView === 'CHAT') {
    if (currentTextType === 'RAMAYANA') bgImage = '/1.jpg';
    else if (currentTextType === 'MAHABHARATA') bgImage = '/2.jpg';
    else if (currentTextType === 'GITA') bgImage = '/3.jpg';
  }

  return (
    <div className="app-container">
      <div className={`history-sidebar ${isSidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <h2>Chat History</h2>
          <button className="close-btn" onClick={() => setIsSidebarOpen(false)}>
            <X size={24} />
          </button>
        </div>
        <div className="sidebar-content">
          <button className="new-chat-btn" onClick={() => handleTextClick('GITA')}>
            + New Gita Chat
          </button>
          <button className="new-chat-btn" onClick={() => handleTextClick('RAMAYANA')} style={{marginTop: '10px'}}>
            + New Ramayana Chat
          </button>
          <button className="new-chat-btn" onClick={() => handleTextClick('MAHABHARATA')} style={{marginTop: '10px'}}>
            + New Mahabharata Chat
          </button>
          <div className="history-list" style={{marginTop: '20px'}}>
            {chatHistory.map((chat) => (
              <div 
                key={chat.id} 
                className={`history-item ${chat.id === currentChatId ? 'active' : ''}`}
                onClick={() => handleLoadChat(chat.id)}
              >
                <div style={{minWidth: '20px'}}><MessageSquare size={16} /></div>
                <div className="history-title">[{chat.text_type === 'RAMAYANA' ? 'Ramayana' : chat.text_type === 'MAHABHARATA' ? 'Mahabharata' : 'Gita'}] {chat.title || 'New Chat'}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
      {isSidebarOpen && <div className="sidebar-overlay" onClick={() => setIsSidebarOpen(false)}></div>}

      <div 
        className={`content-wrapper ${currentView !== 'LANDING' ? 'centered-layout' : ''}`}
        style={{ backgroundImage: `url(${bgImage})` }}
      >
        <div className="overlay"></div>

        <header>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <button className="menu-btn" onClick={() => setIsSidebarOpen(true)}>
              <Menu size={24} color="#e2e8f0" />
            </button>
            <h1 onClick={() => setCurrentView('LANDING')}>Dharmadesham</h1>
          </div>
        </header>

        {/* Cinematic Cosmic Glowing Atmosphere */}
        {currentView === 'LANDING' && (
          <>
            <div className="cosmic-glow cyan-aura"></div>
            <div className="cosmic-glow blue-aura"></div>
            <div className="cosmic-glow gold-bloom"></div>
            <div className="particle p1"></div>
            <div className="particle p2"></div>
            <div className="particle p3"></div>
            <div className="particle p4"></div>
            <div className="particle p5"></div>
            <div className="particle p6"></div>
          </>
        )}
        {currentView === 'LANDING' && (
          <>
            <div className="hero">
              <h2>Ancient Wisdom, Modern Quest</h2>
              <div className="diamond-separator">
                <span className="line"></span>
                <span className="diamond">♦</span>
                <span className="diamond small">♦</span>
                <span className="diamond">♦</span>
                <span className="line"></span>
              </div>
              <p>Explore the vast repository of Vedic texts.<br />Select a category to begin your journey.</p>
            </div>
            
            <div className="category-grid">
              {categories.map((cat) => (
                <div
                  key={cat.id}
                  className={`category-card ${cat.disabled ? 'disabled' : ''}`}
                  onClick={() => handleCategoryClick(cat)}
                >
                  <div className="card-icon">
                    {renderCategoryIcon(cat.id)}
                  </div>
                  <h3>{cat.name}</h3>
                </div>
              ))}
            </div>

            <div className="lotus-separator">
              <span className="line"></span>
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" strokeWidth="1.5">
                <path d="M12 17c-2-2-4-2.5-5-1s-1.5 3.5 1.5 4.5M12 17c2-2 4-2.5 5-1s1.5 3.5-1.5 4.5M12 6c-1.5 3-3 6-3 8.5s1.5 3.5 3 4.5c1.5-1 3-2 3-4.5S13.5 9 12 6Z" fill="#fbbf24" fillOpacity="0.2" />
              </svg>
              <span className="line"></span>
            </div>
          </>
        )}

        {currentView === 'SUBMENU' && (
          <div className="submenu-container">
            <div className="category-grid">
              <div className="category-card" onClick={() => handleTextClick('GITA')}>
                <div className="card-icon">
                  {renderCategoryIcon('bhagavadpadas')}
                </div>
                <div>
                  <h3>Bhagavad Gita</h3>
                  <p className="card-subtitle">The Song of God</p>
                </div>
              </div>
              <div className="category-card" onClick={() => handleTextClick('RAMAYANA')}>
                <div className="card-icon">
                  {renderCategoryIcon('smritis')}
                </div>
                <div>
                  <h3>Ramayana</h3>
                  <p className="card-subtitle">The Epic of Rama</p>
                </div>
              </div>
              <div className="category-card" onClick={() => handleTextClick('MAHABHARATA')}>
                <div className="card-icon">
                  {renderCategoryIcon('puranas')}
                </div>
                <div>
                  <h3>Mahabharata</h3>
                  <p className="card-subtitle">The Great Battle of Dharma</p>
                </div>
              </div>
            </div>
          </div>
        )}

        {currentView === 'CHAT' && (
          <div className="chat-container">
            <div className="chat-header">
              <button className="back-btn" onClick={() => setCurrentView('SUBMENU')}>
                <ChevronLeft size={20} />
                <span>Back to Smritis</span>
              </button>
              <h2>{currentTextType === 'RAMAYANA' ? 'Ramayana' : currentTextType === 'MAHABHARATA' ? 'Mahabharata' : 'Bhagavad Gita'}</h2>
              <div style={{ width: 40 }}></div> {/* Spacer */}
            </div>

            <div className="chat-messages">
              {messages.map((msg, index) => (
                <div key={index} className={`message ${msg.role}`}>
                  <div className="message-bubble">
                    <div className="bot-response">{msg.content}</div>
                  </div>
                </div>
              ))}
              {isLoading && (
                <div className="message bot">
                  <div className="message-bubble" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Loader2 size={18} className="animate-spin" />
                    <span>Consulting the texts...</span>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            <form className="chat-input" onSubmit={handleSendMessage}>
              <div className="input-wrapper">
                <input
                  type="text"
                  placeholder="Ask a question..."
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  disabled={isLoading}
                />
                <button type="submit" className="send-btn" disabled={!inputValue.trim() || isLoading}>
                  <Send size={20} />
                </button>
              </div>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
