import React from 'react';

export default function Toast({ message }) {
  return (
    <div className={`dd-toast ${message ? 'show' : ''}`} role="status" aria-live="polite">
      {message}
    </div>
  );
}

