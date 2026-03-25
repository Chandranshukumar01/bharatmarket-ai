/**
 * Accessibility Manager
 * Implements WCAG 2.1 compliant keyboard navigation and screen reader support
 * Optimized for professional dashboard accessibility
 */

class AccessibilityManager {
  private static instance: AccessibilityManager;
  private focusableElements: HTMLElement[] = [];
  private currentIndex = 0;
  private shortcutsEnabled = true;

  // Bound references for teardown
  private boundHandleKeyDown: (event: KeyboardEvent) => void;
  private boundHandleFocusIn: (event: FocusEvent) => void;
  private injectedStyles: HTMLStyleElement[] = [];

  private constructor() {
    this.boundHandleKeyDown = this.handleKeyDown.bind(this);
    this.boundHandleFocusIn = this.handleFocusIn.bind(this);

    if (typeof window !== 'undefined') {
      this.initializeKeyboardNavigation();
      this.setupSkipLinks();
      this.enhanceFocusIndicators();
    }
  }

  static getInstance(): AccessibilityManager {
    if (!AccessibilityManager.instance) {
      AccessibilityManager.instance = new AccessibilityManager();
    }
    return AccessibilityManager.instance;
  }

  /**
   * Initialize keyboard navigation system
   */
  private initializeKeyboardNavigation(): void {
    if (typeof document === 'undefined') return;
    document.addEventListener('keydown', this.boundHandleKeyDown);
    document.addEventListener('focusin', this.boundHandleFocusIn);
  }

  /**
   * Clean up and destroy singleton handlers (SPA teardown)
   */
  destroy(): void {
    if (typeof document === 'undefined') return;
    document.removeEventListener('keydown', this.boundHandleKeyDown);
    document.removeEventListener('focusin', this.boundHandleFocusIn);
    
    // Remove injected style tags
    this.injectedStyles.forEach(style => {
      if (style.parentNode) {
        style.parentNode.removeChild(style);
      }
    });
    this.injectedStyles = [];
    
    // Reset instance reference to allow clean re-instantiation if needed
    (AccessibilityManager as any).instance = undefined;
  }

  /**
   * Handle keyboard shortcuts
   */
  private handleKeyDown(event: KeyboardEvent): void {
    if (!this.shortcutsEnabled) return;

    // Skip navigation shortcuts
    if (event.altKey && event.key === 's') {
      event.preventDefault();
      this.focusSkipLink('skip-nav');
    }

    // Dashboard navigation shortcuts
    if (event.ctrlKey || event.metaKey) {
      switch (event.key) {
        case '1':
          event.preventDefault();
          this.navigateToSection('dashboard');
          break;
        case '2':
          event.preventDefault();
          this.navigateToSection('generate');
          break;
        case '3':
          event.preventDefault();
          this.navigateToSection('analytics');
          break;
        case '4':
          event.preventDefault();
          this.navigateToSection('history');
          break;
        case '/':
          event.preventDefault();
          this.focusSearch();
          break;
      }
    }

    // Modal navigation
    if (event.key === 'Escape') {
      this.closeModals();
    }

    // Focus trap for dialogs
    if (event.key === 'Tab') {
      this.handleTabTrap(event);
    }
  }

  private router: { push: (url: string) => void } | null = null;

  /**
   * Set the router instance for SPA-friendly navigation
   */
  setRouter(router: { push: (url: string) => void }): void {
    this.router = router;
  }

  /**
   * Navigate to specific sections
   */
  private navigateToSection(section: string): void {
    const links = {
      dashboard: '/dashboard',
      generate: '/dashboard/generate',
      analytics: '/dashboard/analytics',
      history: '/dashboard/history'
    };

    const url = links[section as keyof typeof links];
    if (url) {
      if (this.router && typeof this.router.push === 'function') {
        this.router.push(url);
      } else {
        window.location.href = url;
      }
    }
  }

  /**
   * Focus search input
   */
  private focusSearch(): void {
    const searchInput = document.querySelector('input[type="search"]') as HTMLInputElement;
    if (searchInput) {
      searchInput.focus();
    }
  }

  /**
   * Close open modals
   */
  private closeModals(): void {
    const modals = document.querySelectorAll('[role="dialog"][aria-hidden="false"]');
    modals.forEach(modal => {
      const closeButton = modal.querySelector('[data-close-modal]') as HTMLElement;
      if (closeButton) {
        closeButton.click();
      }
    });
  }

  /**
   * Handle tab trapping in modals
   */
  private handleTabTrap(event: KeyboardEvent): void {
    const activeDialog = document.querySelector('[role="dialog"]:not([aria-hidden="true"])') as HTMLElement;
    if (!activeDialog) return;

    const focusable = this.getFocusableElements(activeDialog);
    if (focusable.length === 0) return;

    const firstElement = focusable[0];
    const lastElement = focusable[focusable.length - 1];

    if (event.shiftKey) {
      if (document.activeElement === firstElement) {
        event.preventDefault();
        lastElement.focus();
      }
    } else {
      if (document.activeElement === lastElement) {
        event.preventDefault();
        firstElement.focus();
      }
    }
  }

  /**
   * Handle focus events
   */
  private handleFocusIn(event: FocusEvent): void {
    const target = event.target as HTMLElement;

    // Ensure proper focus styling
    target.classList.add('focus-visible');

    // Announce important focus changes to screen readers
    if (target.hasAttribute('aria-live')) {
      this.announceToScreenReader(target.textContent || '');
    }
  }

  /**
   * Setup skip links for keyboard users
   */
  private setupSkipLinks(): void {
    const existingSkipLink = document.getElementById('skip-nav');
    if (existingSkipLink) return;

    const skipLink = document.createElement('a');
    skipLink.id = 'skip-nav';
    skipLink.href = '#main-content';
    skipLink.textContent = 'Skip to main content';
    skipLink.className = 'sr-only sr-only-focusable';

    // Add CSS for skip link
    const style = document.createElement('style');
    style.textContent = `
      .sr-only {
        position: absolute;
        width: 1px;
        height: 1px;
        padding: 0;
        margin: -1px;
        overflow: hidden;
        clip: rect(0, 0, 0, 0);
        white-space: nowrap;
        border: 0;
      }
      .sr-only-focusable:focus {
        position: static;
        width: auto;
        height: auto;
        overflow: visible;
        clip: auto;
        white-space: normal;
        padding: 1rem;
        background: var(--primary);
        color: var(--primary-foreground);
        text-decoration: none;
        z-index: 1000;
      }
    `;
    document.head.appendChild(style);
    this.injectedStyles.push(style);

    document.body.insertBefore(skipLink, document.body.firstChild);
  }

  /**
   * Enhance focus indicators for better visibility
   */
  private enhanceFocusIndicators(): void {
    const style = document.createElement('style');
    style.textContent = `
      *:focus-visible {
        outline: 2px solid var(--ring);
        outline-offset: 2px;
      }
      button:focus-visible,
      a:focus-visible {
        box-shadow: 0 0 0 2px var(--background), 0 0 0 4px var(--ring);
      }
      .focus-visible {
        box-shadow: 0 0 0 2px var(--background), 0 0 0 4px var(--ring);
      }
    `;
    document.head.appendChild(style);
    this.injectedStyles.push(style);
  }

  /**
   * Focus a specific skip link
   */
  private focusSkipLink(id: string): void {
    const element = document.getElementById(id);
    if (element) {
      element.focus();
    }
  }

  /**
   * Get all focusable elements within a container
   */
  private getFocusableElements(container: HTMLElement): HTMLElement[] {
    const selector = 'a[href], button, input, textarea, select, details, [tabindex]:not([tabindex="-1"])';
    return Array.from(container.querySelectorAll(selector))
      .filter(el => {
        const element = el as HTMLElement;
        return element.offsetWidth > 0 &&
          element.offsetHeight > 0 &&
          !(element as HTMLButtonElement | HTMLInputElement).disabled;
      }) as HTMLElement[];
  }

  /**
   * Announce messages to screen readers
   */
  announceToScreenReader(message: string): void {
    const announcement = document.createElement('div');
    announcement.setAttribute('aria-live', 'polite');
    announcement.setAttribute('aria-atomic', 'true');
    announcement.className = 'sr-only';
    announcement.textContent = message;

    document.body.appendChild(announcement);

    // Remove after announcement
    setTimeout(() => {
      if (announcement.parentNode) {
        announcement.parentNode.removeChild(announcement);
      }
    }, 1000);
  }

  /**
   * Set up landmark regions for screen readers
   */
  setupLandmarks(): void {
    // Main content landmark
    const main = document.querySelector('main') || document.querySelector('#main-content');
    if (main && !main.hasAttribute('role')) {
      main.setAttribute('role', 'main');
    }

    // Navigation landmark
    const nav = document.querySelector('nav') || document.querySelector('[role="navigation"]');
    if (nav && !nav.hasAttribute('role')) {
      nav.setAttribute('role', 'navigation');
    }

    // Banner landmark
    const header = document.querySelector('header');
    if (header && !header.hasAttribute('role')) {
      header.setAttribute('role', 'banner');
    }

    // Contentinfo landmark
    const footer = document.querySelector('footer');
    if (footer && !footer.hasAttribute('role')) {
      footer.setAttribute('role', 'contentinfo');
    }
  }

  /**
   * Enable/disable keyboard shortcuts
   */
  setShortcutsEnabled(enabled: boolean): void {
    this.shortcutsEnabled = enabled;
  }

  /**
   * Get current shortcut status
   */
  areShortcutsEnabled(): boolean {
    return this.shortcutsEnabled;
  }
}

export const accessibilityManager = AccessibilityManager.getInstance();