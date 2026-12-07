import React from 'react';
import { User, Bell } from 'lucide-react';
import LanguageToggle from '../common/LanguageToggle';

export default function TopBar({ onProfileClick, onNotificationsClick }) {
  return (
    <header className="dd-topbar">
      <button
        type="button"
        className="dd-icon-btn"
        aria-label="Profile & Chat History"
        onClick={onProfileClick}
      >
        <User size={17} strokeWidth={2} />
      </button>

      <LanguageToggle />

      <button
        type="button"
        className="dd-icon-btn"
        aria-label="Notifications & Daily Wisdom"
        onClick={onNotificationsClick}
      >
        <Bell size={17} strokeWidth={2} />
        <span className="dd-notif-dot" />
      </button>
    </header>
  );
}

