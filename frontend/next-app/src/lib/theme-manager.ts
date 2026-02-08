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
    document.documentElement.classList.remove('light', 'dark');
    document.documentElement.classList.add(resolved);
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

// CSS Variables for themes
const themeStyles = `
  :root.light {
    --background: 0 0% 100%;
    --foreground: 222.2 47.4% 11.2%;
    --card: 0 0% 100%;
    --card-foreground: 222.2 47.4% 11.2%;
    --popover: 0 0% 100%;
    --popover-foreground: 222.2 47.4% 11.2%;
    --primary: 221.2 83.2% 53.3%;
    --primary-foreground: 210 40% 98%;
    --secondary: 210 40% 96.1%;
    --secondary-foreground: 222.2 47.4% 11.2%;
    --muted: 210 40% 96.1%;
    --muted-foreground: 215.4 16.3% 46.9%;
    --accent: 210 40% 96.1%;
    --accent-foreground: 222.2 47.4% 11.2%;
    --destructive: 0 100% 50%;
    --destructive-foreground: 210 40% 98%;
    --border: 214.3 31.8% 91.4%;
    --input: 214.3 31.8% 91.4%;
    --ring: 221.2 83.2% 53.3%;
    --radius: 0.5rem;
  }

  :root.dark {
    --background: 224 71% 4%;
    --foreground: 213 31% 91%;
    --card: 224 71% 4%;
    --card-foreground: 213 31% 91%;
    --popover: 224 71% 4%;
    --popover-foreground: 213 31% 91%;
    --primary: 210 40% 98%;
    --primary-foreground: 222.2 47.4% 1.2%;
    --secondary: 215 27.9% 16.9%;
    --secondary-foreground: 210 40% 98%;
    --muted: 215 27.9% 16.9%;
    --muted-foreground: 217.9 10.6% 64.9%;
    --accent: 215 27.9% 16.9%;
    --accent-foreground: 210 40% 98%;
    --destructive: 0 63% 31%;
    --destructive-foreground: 210 40% 98%;
    --border: 215 27.9% 16.9%;
    --input: 215 27.9% 16.9%;
    --ring: 216 34% 17%;
    --radius: 0.5rem;
  }
`;

// Inject theme styles
if (typeof document !== 'undefined') {
  const styleSheet = document.createElement('style');
  styleSheet.textContent = themeStyles;
  document.head.appendChild(styleSheet);
}

export const themeManager = ThemeManager.getInstance();