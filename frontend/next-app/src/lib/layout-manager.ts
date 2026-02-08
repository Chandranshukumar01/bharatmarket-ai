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
      this.setupTouchOptimizations();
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
    if (typeof window === 'undefined') return 1024; // Default to desktop for SSR
    return window.innerWidth;
  }

  /**
   * Check if current viewport matches a breakpoint
   */
  isBreakpoint(breakpoint: keyof typeof this.breakpoints): boolean {
    return this.currentBreakpoint === breakpoint;
  }

  /**
   * Check if viewport is at least a certain size
   */
  isMinBreakpoint(breakpoint: keyof typeof this.breakpoints): boolean {
    const currentWidth = this.getViewportWidth();
    return currentWidth >= this.breakpoints[breakpoint];
  }

  /**
   * Check if viewport is below a certain size
   */
  isMaxBreakpoint(breakpoint: keyof typeof this.breakpoints): boolean {
    const currentWidth = this.getViewportWidth();
    return currentWidth < this.breakpoints[breakpoint];
  }

  /**
   * Subscribe to layout changes
   */
  subscribe(listener: (breakpoint: string, width: number) => void): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  /**
   * Apply responsive classes to elements
   */
  applyResponsiveClasses(element: HTMLElement): void {
    const width = this.getViewportWidth();

    // Remove existing responsive classes
    element.classList.remove(
      'bp-xs', 'bp-sm', 'bp-md', 'bp-lg', 'bp-xl', 'bp-2xl',
      'mobile', 'tablet', 'desktop'
    );

    // Add current breakpoint class
    element.classList.add(`bp-${this.currentBreakpoint}`);

    // Add device type classes
    if (width < this.breakpoints.sm) {
      element.classList.add('mobile');
    } else if (width < this.breakpoints.lg) {
      element.classList.add('tablet');
    } else {
      element.classList.add('desktop');
    }
  }

  /**
   * Optimize grid layouts for current viewport
   */
  optimizeGridLayout(container: HTMLElement, items: HTMLElement[]): void {
    const width = this.getViewportWidth();
    let columns = 1;

    if (width >= this.breakpoints.xl) {
      columns = 4;
    } else if (width >= this.breakpoints.lg) {
      columns = 3;
    } else if (width >= this.breakpoints.md) {
      columns = 2;
    }

    // Apply CSS grid
    container.style.display = 'grid';
    container.style.gridTemplateColumns = `repeat(${columns}, 1fr)`;
    container.style.gap = '1rem';
  }

  /**
   * Handle sidebar collapse/expand based on viewport
   */
  setupSidebarBehavior(sidebar: HTMLElement, toggleButton: HTMLElement): void {
    const shouldCollapse = this.isMaxBreakpoint('lg');

    if (shouldCollapse) {
      sidebar.classList.add('collapsed');
      sidebar.setAttribute('aria-hidden', 'true');
    } else {
      sidebar.classList.remove('collapsed');
      sidebar.setAttribute('aria-hidden', 'false');
    }

    // Setup toggle button for mobile
    if (this.isMaxBreakpoint('lg')) {
      toggleButton.style.display = 'block';
      toggleButton.addEventListener('click', () => {
        sidebar.classList.toggle('expanded');
        sidebar.setAttribute('aria-hidden',
          sidebar.classList.contains('expanded') ? 'false' : 'true');
      });
    } else {
      toggleButton.style.display = 'none';
    }
  }

  /**
   * Optimize chart sizing for current viewport
   */
  optimizeChartSize(chartContainer: HTMLElement): void {
    const width = this.getViewportWidth();
    let height = 300;

    if (width >= this.breakpoints.xl) {
      height = 400;
    } else if (width < this.breakpoints.sm) {
      height = 250;
    }

    chartContainer.style.height = `${height}px`;
  }

  /**
   * Apply touch-friendly optimizations
   */
  private setupTouchOptimizations(): void {
    // Add touch-specific CSS
    const style = document.createElement('style');
    style.textContent = `
      @media (hover: none) and (pointer: coarse) {
        /* Touch device optimizations */
        button, a {
          min-height: 44px;
          min-width: 44px;
        }
        
        .touch-target {
          min-height: 44px;
          min-width: 44px;
        }
        
        /* Larger tap targets on mobile */
        .mobile .btn, .mobile .card {
          min-height: 48px;
        }
        
        /* Scroll snap for mobile carousels */
        .mobile .carousel {
          scroll-snap-type: x mandatory;
        }
        
        .mobile .carousel-item {
          scroll-snap-align: start;
        }
      }
      
      /* Reduced motion preferences */
      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
          animation-duration: 0.01ms !important;
          animation-iteration-count: 1 !important;
          transition-duration: 0.01ms !important;
        }
      }
    `;
    document.head.appendChild(style);
  }

  /**
   * Detect current breakpoint
   */
  private detectBreakpoint(): void {
    const width = this.getViewportWidth();
    let newBreakpoint: keyof typeof this.breakpoints = 'xs';

    // Find the largest breakpoint that fits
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

  /**
   * Setup resize observer for dynamic layout updates
   */
  private setupResizeObserver(): void {
    this.resizeObserver = new ResizeObserver(() => {
      this.detectBreakpoint();
    });

    this.resizeObserver.observe(document.body);
  }

  /**
   * Notify all listeners of layout changes
   */
  private notifyListeners(): void {
    const width = this.getViewportWidth();
    this.listeners.forEach(listener =>
      listener(this.currentBreakpoint, width)
    );
  }

  /**
   * Cleanup resources
   */
  destroy(): void {
    if (this.resizeObserver) {
      this.resizeObserver.disconnect();
    }
  }

  /**
   * Get CSS media query for a breakpoint
   */
  getMediaQuery(breakpoint: keyof typeof this.breakpoints, direction: 'min' | 'max' = 'min'): string {
    const width = this.breakpoints[breakpoint];
    return `(${direction}-width: ${width}px)`;
  }

  /**
   * Apply responsive typography
   */
  applyResponsiveTypography(): void {
    const style = document.createElement('style');
    style.textContent = `
      html {
        font-size: 16px;
      }
      
      @media (min-width: ${this.breakpoints.sm}px) {
        html { font-size: 17px; }
      }
      
      @media (min-width: ${this.breakpoints.md}px) {
        html { font-size: 18px; }
      }
      
      @media (min-width: ${this.breakpoints.lg}px) {
        html { font-size: 19px; }
      }
      
      @media (min-width: ${this.breakpoints.xl}px) {
        html { font-size: 20px; }
      }
    `;
    document.head.appendChild(style);
  }
}

// Initialize layout manager
export const layoutManager = LayoutManager.getInstance();

// Convenience hook for React components
export function useBreakpoint(): {
  breakpoint: keyof typeof BREAKPOINTS;
  isMobile: boolean;
  isTablet: boolean;
  isDesktop: boolean;
} {
  const [breakpoint, setBreakpoint] = useState<keyof typeof BREAKPOINTS>(layoutManager.getCurrentBreakpoint());
  const [width, setWidth] = useState(layoutManager.getViewportWidth());

  useEffect(() => {
    const unsubscribe = layoutManager.subscribe((newBreakpoint, newWidth) => {
      setBreakpoint(newBreakpoint as keyof typeof BREAKPOINTS);
      setWidth(newWidth);
    });

    return unsubscribe;
  }, []);

  return {
    breakpoint,
    isMobile: width < BREAKPOINTS.sm,
    isTablet: width >= BREAKPOINTS.sm && width < BREAKPOINTS.lg,
    isDesktop: width >= BREAKPOINTS.lg
  };
}

// Export breakpoint constants
export const BREAKPOINTS = {
  xs: 0,
  sm: 640,
  md: 768,
  lg: 1024,
  xl: 1280,
  '2xl': 1536
};