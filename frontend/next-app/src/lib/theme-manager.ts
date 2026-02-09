/**
 * Theme Management System
 * Supports dark/light mode with system preference detection
 * Persists user preferences in localStorage
 */

export type Theme = 'light' | 'dark' | 'system';

class ThemeManager {
  private static instance: ThemeManager;
  private currentTheme: Theme = 'system';
  private listeners: Array<(theme: Theme) => void> = [];

  private constructor() {
    // Safety check for SSR
    if (typeof window !== 'undefined') {
      // Load saved theme preference
      const savedTheme = localStorage.getItem('theme') as Theme;
      if (savedTheme) {
        this.currentTheme = savedTheme;
      }

      // Apply initial theme
      this.applyTheme();

      // Listen for system preference changes
      window.matchMedia('(prefers-color-scheme: dark)')
        .addEventListener('change', () => {
          if (this.currentTheme === 'system') {
            this.applyTheme();
          }
        });
    }
  }


  static getInstance(): ThemeManager {
    if (!ThemeManager.instance) {
      ThemeManager.instance = new ThemeManager();
    }
    return ThemeManager.instance;
  }

  /**
   * Get current effective theme (resolved from system if needed)
   */
  getCurrentTheme(): Theme {
    return this.currentTheme;
  }

  /**
   * Get resolved theme (light or dark)
   */
  getResolvedTheme(): 'light' | 'dark' {
    if (this.currentTheme === 'system') {
      if (typeof window !== 'undefined') {
        return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
      }
      return 'light'; // Default for SSR
    }
    return this.currentTheme;
  }


  /**
   * Set theme preference
   */
  setTheme(theme: Theme): void {
    this.currentTheme = theme;
    localStorage.setItem('theme', theme);
    this.applyTheme();
    this.notifyListeners();
  }

  /**
   * Toggle between light and dark mode
   */
  toggleTheme(): void {
    const resolved = this.getResolvedTheme();
    this.setTheme(resolved === 'light' ? 'dark' : 'light');
  }

  /**
   * Apply theme to document
   */
  private applyTheme(): void {
    if (typeof document === 'undefined') return;
    const resolved = this.getResolvedTheme();

    const root = document.documentElement;
    root.classList.remove('light', 'dark');
    root.classList.add(resolved);

    // Set color-scheme property for system UI elements (scrollbars, etc)
    root.style.colorScheme = resolved;
  }


  /**
   * Subscribe to theme changes
   */
  subscribe(listener: (theme: Theme) => void): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  /**
   * Notify all listeners of theme change
   */
  private notifyListeners(): void {
    this.listeners.forEach(listener => listener(this.currentTheme));
  }

  /**
   * Get theme icon for UI
   */
  getThemeIcon(): string {
    const resolved = this.getResolvedTheme();
    return resolved === 'light' ? '☀️' : '🌙';
  }

  /**
   * Get theme label for UI
   */
  getThemeLabel(): string {
    switch (this.currentTheme) {
      case 'light': return 'Light';
      case 'dark': return 'Dark';
      case 'system': return 'System';
      default: return 'System';
    }
  }
}

export const themeManager = ThemeManager.getInstance();