import React from 'react';

export function LotusEmblem({ size = 28, color = 'currentColor' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 24" fill="none" xmlns="http://www.w3.org/2000/svg">
      <path
        d="M16 3C13.5 7 12.2 10.5 12.2 13.8C12.2 16.5 13.9 18.6 16 19.8C18.1 18.6 19.8 16.5 19.8 13.8C19.8 10.5 18.5 7 16 3Z"
        stroke={color}
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M12.2 14.5C9.5 12.2 6.8 11.8 4.5 12.8C5.2 16.2 8.2 19 13.5 19.8"
        stroke={color}
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M19.8 14.5C22.5 12.2 25.2 11.8 27.5 12.8C26.8 16.2 23.8 19 18.5 19.8"
        stroke={color}
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M13 8.5C10.2 7.5 7.8 8.2 6.5 10.2"
        stroke={color}
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <path
        d="M19 8.5C21.8 7.5 24.2 8.2 25.5 10.2"
        stroke={color}
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <path
        d="M9 21.5H23"
        stroke={color}
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function TopicIcon({ type, size = 24, color = '#d86d1c' }) {
  switch (type) {
    case 'lotus':
      return <LotusEmblem size={size} color={color} />;
    case 'infinity':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M18.178 8c5.096 0 5.096 8 0 8-5.095 0-7.133-8-12.739-8-4.585 0-4.585 8 0 8 5.606 0 7.644-8 12.74-8z" />
        </svg>
      );
    case 'meditation':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="5.5" r="2.3" />
          <path d="M7.5 14.5c1-2.5 2.5-4 4.5-4s3.5 1.5 4.5 4" />
          <path d="M5 18.5c2-1.5 4.5-2 7-2s5 .5 7 2" />
          <path d="M6.5 20.5h11" />
        </svg>
      );
    case 'people':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="9" cy="7.5" r="2.5" />
          <circle cx="15.5" cy="8.5" r="2" />
          <path d="M4 18.5c0-2.8 2.2-5 5-5s5 2.2 5 5" />
          <path d="M14 18.5c.3-2 1.8-3.5 3.8-3.5 1.5 0 2.7.9 3.2 2.3" />
        </svg>
      );
    default:
      return <LotusEmblem size={size} color={color} />;
  }
}

