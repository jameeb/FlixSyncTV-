/**
 * TV Navigation Component
 * D-pad friendly navigation for Roku, Fire TV, Android TV
 */

import React, { useEffect, useRef, useState } from 'react';
import { isTVPlatform, supportsDPad } from '@/utils/platformDetection';

const TVNavigation = ({ children, onSelect, className = '' }) => {
  const containerRef = useRef(null);
  const [focusedIndex, setFocusedIndex] = useState(0);
  const [focusableElements, setFocusableElements] = useState([]);

  useEffect(() => {
    if (!isTVPlatform()) return;

    const updateFocusableElements = () => {
      if (containerRef.current) {
        const elements = containerRef.current.querySelectorAll(
          'button, a, [tabindex="0"], input, select, [data-focusable="true"]'
        );
        setFocusableElements(Array.from(elements));
      }
    };

    updateFocusableElements();
    
    // Update on DOM changes
    const observer = new MutationObserver(updateFocusableElements);
    if (containerRef.current) {
      observer.observe(containerRef.current, { childList: true, subtree: true });
    }

    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!isTVPlatform() || focusableElements.length === 0) return;

    const handleKeyDown = (e) => {
      let newIndex = focusedIndex;

      switch (e.key) {
        case 'ArrowUp':
          e.preventDefault();
          newIndex = Math.max(0, focusedIndex - 1);
          break;
        case 'ArrowDown':
          e.preventDefault();
          newIndex = Math.min(focusableElements.length - 1, focusedIndex + 1);
          break;
        case 'ArrowLeft':
          e.preventDefault();
          newIndex = Math.max(0, focusedIndex - 1);
          break;
        case 'ArrowRight':
          e.preventDefault();
          newIndex = Math.min(focusableElements.length - 1, focusedIndex + 1);
          break;
        case 'Enter':
        case ' ':
          e.preventDefault();
          if (focusableElements[focusedIndex]) {
            focusableElements[focusedIndex].click();
            onSelect?.(focusedIndex);
          }
          break;
        default:
          return;
      }

      setFocusedIndex(newIndex);
      focusableElements[newIndex]?.focus();
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [focusedIndex, focusableElements, onSelect]);

  // Focus first element on mount for TV
  useEffect(() => {
    if (isTVPlatform() && focusableElements[0]) {
      focusableElements[0].focus();
    }
  }, [focusableElements]);

  return (
    <div 
      ref={containerRef} 
      className={`tv-navigation ${className}`}
      data-tv-container="true"
    >
      {children}
    </div>
  );
};

// TV-optimized focusable button
export const TVButton = ({ children, onClick, className = '', autoFocus = false }) => {
  const isTV = isTVPlatform();
  
  return (
    <button
      onClick={onClick}
      autoFocus={autoFocus}
      data-focusable="true"
      className={`
        ${className}
        ${isTV ? 'tv-focus:ring-4 tv-focus:ring-purple-500 tv-focus:scale-105 transition-transform' : ''}
        focus:outline-none focus:ring-2 focus:ring-purple-500
      `}
    >
      {children}
    </button>
  );
};

export default TVNavigation;
