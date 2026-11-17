import React from 'react';
import { Home, MessageCircle, BookOpen, Bookmark } from 'lucide-react';

export default function BottomNav({ activeScreen, onNavigate }) {
  const navItems = [
    { id: 'home', label: 'Home', icon: Home },
    { id: 'chat', label: 'Chat', icon: MessageCircle },
    { id: 'knowledge', label: 'Knowledge', icon: BookOpen },
    { id: 'saved', label: 'Saved', icon: Bookmark }
  ];

  // Keep 'knowledge' highlighted when user is inside 'verify' sub-screen
  const effectiveTab = activeScreen === 'verify' ? 'knowledge' : activeScreen;

  return (
    <nav className="dd-bottom-nav" aria-label="Main navigation">
      {navItems.map((item) => {
        const NavIcon = item.icon;
        const isActive = effectiveTab === item.id;
        return (
          <button
            key={item.id}
            type="button"
            className={isActive ? 'active' : ''}
            onClick={() => onNavigate(item.id)}
          >
            <NavIcon size={19} strokeWidth={isActive ? 2.3 : 1.8} />
            <span>{item.label}</span>
          </button>
        );
      })}
    </nav>
  );
}
