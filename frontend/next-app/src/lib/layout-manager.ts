import { useState, useEffect } from 'react';

/**
 * Responsive Layout Manager
 * Handles adaptive dashboard layouts for different screen sizes
 * Optimized for mobile, tablet, and desktop experiences
 */

class LayoutManager {
  private static instance: LayoutManager;
  public readonly breakpoints = {
    xs: 0,      // Extra small devices (phones)
    sm: 640,    // Small devices (tablets)
    md: 768,    // Medium devices (small laptops)
    lg: 1024,   // Large devices (desktops)
    xl: 1280,   // Extra large devices
    '2xl': 1536 // 2X large devices
  };

  private currentBreakpoint: keyof typeof this.breakpoints = 'md';
  private resizeObserver: ResizeObserver | null = null;
  private listeners: Array<(breakpoint: string, width: number) => void> = [];

  private constructor() {
    if (typeof window !== 'undefined') {
      this.detectBreakpoint();
      this.setupResizeObserver();
    }
  }

  static getInstance(): LayoutManager {
    if (!LayoutManager.instance) {
      LayoutManager.instance = new LayoutManager();
    }
    return LayoutManager.instance;
  }

  /**
   * Get current breakpoint
   */
  getCurrentBreakpoint(): keyof typeof this.breakpoints {
    return this.currentBreakpoint;
  }

  /**
   * Get current viewport width
   */
  getViewportWidth(): number {
    if (typeof window === 'undefined') return 1024;
    return window.innerWidth;
  }

  /**
   * Subscribe to layout changes
   */
  subscribe(listener: (breakpoint: keyof typeof this.breakpoints, width: number) => void): () => void {
    this.listeners.push(listener as any);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener as any);
    };
  }

  /**
   * Detect current breakpoint
   */
  private detectBreakpoint(): void {
    const width = this.getViewportWidth();
    let newBreakpoint: keyof typeof this.breakpoints = 'xs';

    for (const [breakpoint, minWidth] of Object.entries(this.breakpoints)) {
      if (width >= minWidth) {
        newBreakpoint = breakpoint as keyof typeof this.breakpoints;
      }
    }

    if (newBreakpoint !== this.currentBreakpoint) {
      this.currentBreakpoint = newBreakpoint;
      this.notifyListeners();
    }
  }

  private setupResizeObserver(): void {
    this.resizeObserver = new ResizeObserver(() => {
      this.detectBreakpoint();
    });
    this.resizeObserver.observe(document.body);
  }

  private notifyListeners(): void {
    const width = this.getViewportWidth();
    this.listeners.forEach(listener =>
      (listener as any)(this.currentBreakpoint, width)
    );
  }

  destroy(): void {
    if (this.resizeObserver) {
      this.resizeObserver.disconnect();
    }
  }
}

export const layoutManager = LayoutManager.getInstance();

export const BREAKPOINTS = layoutManager.breakpoints;

export function useBreakpoint() {
  const [layoutState, setLayoutState] = useState({
    breakpoint: layoutManager.getCurrentBreakpoint(),
    width: layoutManager.getViewportWidth()
  });

  useEffect(() => {
    const unsubscribe = layoutManager.subscribe((newBreakpoint, newWidth) => {
      setLayoutState({
        breakpoint: newBreakpoint as keyof typeof BREAKPOINTS,
        width: newWidth
      });
    });

    return unsubscribe;
  }, []);

  return {
    ...layoutState,
    isMobile: layoutState.width < BREAKPOINTS.sm,
    isTablet: layoutState.width >= BREAKPOINTS.sm && layoutState.width < BREAKPOINTS.lg,
    isDesktop: layoutState.width >= BREAKPOINTS.lg
  };
}