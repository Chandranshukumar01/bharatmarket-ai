import { useState, useEffect, useCallback } from 'react';

/**
 * Shareable Dashboard Views
 * URL-encoded state management for filterable, bookmarkable dashboards
 * Enables collaboration and persistent view configurations
 */

interface DashboardViewState {
  filters: Record<string, unknown>;
  sorting: {
    field: string;
    direction: 'asc' | 'desc';
  };
  layout: {
    gridColumns: number;
    visibleWidgets: string[];
    widgetPositions: Record<string, { x: number; y: number }>;
  };
  chartSettings: {
    timeRange: string;
    metrics: string[];
    aggregation: 'hourly' | 'daily' | 'weekly' | 'monthly';
  };
  uiPreferences: {
    theme: 'light' | 'dark' | 'system';
    density: 'compact' | 'comfortable' | 'spacious';
    animations: boolean;
  };
}

interface DashboardPreset {
  id: string;
  name: string;
  state: DashboardViewState;
  createdAt: string;
}

class DashboardViewManager {
  private static instance: DashboardViewManager;
  private currentState: DashboardViewState;
  private defaultState: DashboardViewState;
  private listeners: Array<(state: DashboardViewState) => void> = [];
  private history: DashboardViewState[] = [];
  private historyIndex = -1;

  private constructor() {
    this.defaultState = this.createDefaultState();
    this.currentState = this.defaultState;

    // Safety check for SSR
    if (typeof window !== 'undefined') {
      this.currentState = this.loadFromUrl() || this.loadFromStorage() || this.defaultState;
      this.setupUrlSync();
      this.setupKeyboardShortcuts();
    }
  }


  static getInstance(): DashboardViewManager {
    if (!DashboardViewManager.instance) {
      DashboardViewManager.instance = new DashboardViewManager();
    }
    return DashboardViewManager.instance;
  }

  /**
   * Get current dashboard state
   */
  getState(): DashboardViewState {
    return { ...this.currentState };
  }

  /**
   * Update dashboard state
   */
  setState(newState: Partial<DashboardViewState>, options: {
    persist?: boolean;
    addToHistory?: boolean;
    notify?: boolean;
  } = {}): void {
    const { persist = true, addToHistory = true, notify = true } = options;

    const previousState = { ...this.currentState };
    this.currentState = { ...this.currentState, ...newState };

    if (addToHistory) {
      this.addToHistory(previousState);
    }

    if (persist) {
      this.saveToStorage();
      this.updateUrl();
    }

    if (notify) {
      this.notifyListeners();
    }
  }

  /**
   * Update specific filter
   */
  setFilter(key: string, value: unknown): void {
    this.setState({
      filters: { ...this.currentState.filters, [key]: value }
    });
  }

  /**
   * Get filter value
   */
  getFilter(key: string): unknown {
    return this.currentState.filters[key];
  }

  /**
   * Reset to default state
   */
  resetToDefault(): void {
    this.setState(this.defaultState);
  }

  /**
   * Save current view as named preset
   */
  savePreset(name: string): string {
    const presetId = `preset_${Date.now()}_${Math.random().toString(36).substring(2, 11)}`;
    const preset: DashboardPreset = {
      id: presetId,
      name,
      state: this.currentState,
      createdAt: new Date().toISOString()
    };

    try {
      const presets = this.loadPresets();
      presets[presetId] = preset;
      localStorage.setItem('dashboard_presets', JSON.stringify(presets));
      return presetId;
    } catch (error) {
      console.warn('Failed to save preset:', error);
      return '';
    }
  }

  /**
   * Load named preset
   */
  loadPreset(presetId: string): boolean {
    try {
      const presets = this.loadPresets();
      const preset = presets[presetId];
      if (preset) {
        this.setState(preset.state);
        return true;
      }
      return false;
    } catch (error) {
      console.warn('Failed to load preset:', error);
      return false;
    }
  }

  /**
   * Get all saved presets
   */
  getPresets(): Array<{ id: string; name: string; createdAt: string }> {
    try {
      const presets = this.loadPresets();
      return Object.values(presets).map(preset => ({
        id: preset.id,
        name: preset.name,
        createdAt: preset.createdAt
      }));
    } catch (error) {
      console.warn('Failed to load presets:', error);
      return [];
    }
  }

  /**
   * Delete preset
   */
  deletePreset(presetId: string): void {
    try {
      const presets = this.loadPresets();
      delete presets[presetId];
      localStorage.setItem('dashboard_presets', JSON.stringify(presets));
    } catch (error) {
      console.warn('Failed to delete preset:', error);
    }
  }

  /**
   * Undo last state change
   */
  undo(): boolean {
    if (this.historyIndex > 0) {
      this.historyIndex--;
      this.currentState = { ...this.history[this.historyIndex] };
      this.notifyListeners();
      this.updateUrl();
      return true;
    }
    return false;
  }

  /**
   * Redo undone state change
   */
  redo(): boolean {
    if (this.historyIndex < this.history.length - 1) {
      this.historyIndex++;
      this.currentState = { ...this.history[this.historyIndex] };
      this.notifyListeners();
      this.updateUrl();
      return true;
    }
    return false;
  }

  canUndo(): boolean {
    return this.historyIndex > 0;
  }

  canRedo(): boolean {
    return this.historyIndex < this.history.length - 1;
  }

  /**
   * Generate shareable URL for current state
   */
  generateShareUrl(baseUrl: string = window.location.origin): string {
    const stateParam = this.encodeState(this.currentState);
    const url = new URL(baseUrl);
    url.searchParams.set('view', stateParam);
    return url.toString();
  }

  /**
   * Subscribe to state changes
   */
  subscribe(listener: (state: DashboardViewState) => void): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  /**
   * Export current state
   */
  exportState(): string {
    return JSON.stringify(this.currentState, null, 2);
  }

  /**
   * Import state from JSON
   */
  importState(stateJson: string): boolean {
    try {
      const state = JSON.parse(stateJson);
      this.setState(state);
      return true;
    } catch (error) {
      console.warn('Failed to import state:', error);
      return false;
    }
  }

  // Private methods
  private createDefaultState(): DashboardViewState {
    return {
      filters: {},
      sorting: {
        field: 'created_at',
        direction: 'desc'
      },
      layout: {
        gridColumns: 2,
        visibleWidgets: ['performance', 'trends', 'distribution', 'roi'],
        widgetPositions: {
          performance: { x: 0, y: 0 },
          trends: { x: 1, y: 0 },
          distribution: { x: 0, y: 1 },
          roi: { x: 1, y: 1 }
        }
      },
      chartSettings: {
        timeRange: '7d',
        metrics: ['cultural_score', 'roi'],
        aggregation: 'daily'
      },
      uiPreferences: {
        theme: 'system',
        density: 'comfortable',
        animations: true
      }
    };
  }

  private loadFromUrl(): DashboardViewState | null {
    try {
      const urlParams = new URLSearchParams(window.location.search);
      const stateParam = urlParams.get('view');
      if (stateParam) {
        return this.decodeState(stateParam);
      }
      return null;
    } catch (error) {
      console.warn('Failed to load state from URL:', error);
      return null;
    }
  }

  private loadFromStorage(): DashboardViewState | null {
    try {
      const saved = localStorage.getItem('dashboard_state');
      return saved ? JSON.parse(saved) : null;
    } catch (error) {
      console.warn('Failed to load state from storage:', error);
      return null;
    }
  }

  private saveToStorage(): void {
    try {
      localStorage.setItem('dashboard_state', JSON.stringify(this.currentState));
    } catch (error) {
      console.warn('Failed to save state to storage:', error);
    }
  }

  private loadPresets(): Record<string, DashboardPreset> {
    try {
      const saved = localStorage.getItem('dashboard_presets');
      return saved ? JSON.parse(saved) : {};
    } catch (error) {
      console.warn('Failed to load presets:', error);
      return {};
    }
  }

  private encodeState(state: DashboardViewState): string {
    try {
      const jsonString = JSON.stringify(state);
      // Compress using LZ-string or similar library for production
      return btoa(encodeURIComponent(jsonString));
    } catch (error) {
      console.warn('Failed to encode state:', error);
      return '';
    }
  }

  private decodeState(encodedState: string): DashboardViewState | null {
    try {
      const jsonString = decodeURIComponent(atob(encodedState));
      return JSON.parse(jsonString);
    } catch (error) {
      console.warn('Failed to decode state:', error);
      return null;
    }
  }

  private updateUrl(): void {
    try {
      const stateParam = this.encodeState(this.currentState);
      const url = new URL(window.location.href);

      if (stateParam) {
        url.searchParams.set('view', stateParam);
      } else {
        url.searchParams.delete('view');
      }

      window.history.replaceState({}, '', url.toString());
    } catch (error) {
      console.warn('Failed to update URL:', error);
    }
  }

  private addToHistory(state: DashboardViewState): void {
    // Limit history to prevent memory issues
    if (this.history.length > 50) {
      this.history.shift();
      this.historyIndex--;
    }

    this.history = this.history.slice(0, this.historyIndex + 1);
    this.history.push(state);
    this.historyIndex = this.history.length - 1;
  }

  private setupUrlSync(): void {
    // Listen for back/forward navigation
    window.addEventListener('popstate', () => {
      const newState = this.loadFromUrl();
      if (newState) {
        this.currentState = newState;
        this.notifyListeners();
      }
    });
  }

  private setupKeyboardShortcuts(): void {
    document.addEventListener('keydown', (event) => {
      // Ctrl/Cmd + Z for undo
      if ((event.ctrlKey || event.metaKey) && event.key === 'z' && !event.shiftKey) {
        event.preventDefault();
        this.undo();
      }

      // Ctrl/Cmd + Shift + Z for redo
      if ((event.ctrlKey || event.metaKey) && event.key === 'z' && event.shiftKey) {
        event.preventDefault();
        this.redo();
      }

      // Ctrl/Cmd + S to save preset
      if ((event.ctrlKey || event.metaKey) && event.key === 's') {
        event.preventDefault();
        // Would trigger save preset dialog
      }
    });
  }

  private notifyListeners(): void {
    this.listeners.forEach(listener => listener(this.currentState));
  }
}

export const dashboardViewManager = DashboardViewManager.getInstance();

// React hook for dashboard state
export function useDashboardView(): {
  state: DashboardViewState;
  setState: (newState: Partial<DashboardViewState>, options?: { persist?: boolean; addToHistory?: boolean; notify?: boolean }) => void;
  setFilter: (key: string, value: unknown) => void;
  getFilter: (key: string) => unknown;
  canUndo: boolean;
  canRedo: boolean;
  undo: () => void;
  redo: () => void;
} {
  const [state, setState] = useState(() => dashboardViewManager.getState());
  const [canUndo, setCanUndo] = useState(() => dashboardViewManager.canUndo());
  const [canRedo, setCanRedo] = useState(() => dashboardViewManager.canRedo());

  useEffect(() => {
    const unsubscribe = dashboardViewManager.subscribe((newState) => {
      setState(newState);
      setCanUndo(dashboardViewManager.canUndo());
      setCanRedo(dashboardViewManager.canRedo());
    });

    return unsubscribe;
  }, []);

  const setViewState = useCallback((newState: Partial<DashboardViewState>, options?: { persist?: boolean; addToHistory?: boolean; notify?: boolean }) => {
    dashboardViewManager.setState(newState, options);
  }, []);

  const setFilter = useCallback((key: string, value: unknown) => {
    dashboardViewManager.setFilter(key, value);
  }, []);

  const getFilter = useCallback((key: string) => {
    return dashboardViewManager.getFilter(key);
  }, []);

  const undo = useCallback(() => {
    dashboardViewManager.undo();
  }, []);

  const redo = useCallback(() => {
    dashboardViewManager.redo();
  }, []);

  return {
    state,
    setState: setViewState,
    setFilter,
    getFilter,
    canUndo,
    canRedo,
    undo,
    redo
  };
}

// Hook for specific dashboard features
export function useDashboardFilters(): {
  filters: Record<string, unknown>;
  setFilter: (key: string, value: unknown) => void;
  clearFilters: () => void;
} {
  const { state, setState } = useDashboardView();

  const setFilter = useCallback((key: string, value: unknown) => {
    setState({ filters: { ...state.filters, [key]: value } });
  }, [state.filters, setState]);

  const clearFilters = useCallback(() => {
    setState({ filters: {} });
  }, [setState]);

  return {
    filters: state.filters,
    setFilter,
    clearFilters
  };
}
