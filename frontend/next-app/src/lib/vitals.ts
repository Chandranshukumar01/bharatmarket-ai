"use client";

import { onCLS, onFCP, onINP, onLCP, onTTFB, type Metric } from 'web-vitals';

interface VitalsMetric {
  name: string;
  value: number;
  id: string;
  delta?: number;
  entries?: Metric['entries'];
  navigationType?: Metric['navigationType'];
}

interface WindowWithGtag extends Window {
  gtag?: (
    command: 'event',
    eventName: string,
    eventParams: {
      event_category: string;
      value: number;
      event_label: string;
      non_interaction: boolean;
    }
  ) => void;
}

function sendToAnalytics(metric: VitalsMetric) {
  // Log to console in development
  if (process.env.NODE_ENV === 'development') {
    console.log(`[Web Vitals] ${metric.name}: ${metric.value}`, metric);
  }

  // Send to analytics endpoint
  const body = JSON.stringify({
    name: metric.name,
    value: metric.value,
    id: metric.id,
    delta: metric.delta,
    navigationType: metric.navigationType,
    timestamp: new Date().toISOString(),
    pathname: typeof window !== 'undefined' ? window.location.pathname : '',
  });

  // Use Beacon API if available, fallback to fetch
  if (typeof navigator !== 'undefined' && navigator.sendBeacon) {
    navigator.sendBeacon('/api/vitals', body);
  } else if (typeof fetch !== 'undefined') {
    fetch('/api/vitals', {
      body,
      method: 'POST',
      keepalive: true,
    }).catch(() => {
      // Silently fail - analytics should not break the app
    });
  }

  // Send to Google Analytics if available
  const win = typeof window !== 'undefined' ? (window as unknown as WindowWithGtag) : null;
  if (win?.gtag) {
    win.gtag('event', metric.name, {
      event_category: 'Web Vitals',
      value: Math.round(metric.name === 'CLS' ? metric.value * 1000 : metric.value),
      event_label: metric.id,
      non_interaction: true,
    });
  }
}

export function reportWebVitals() {
  if (typeof window === 'undefined') return;

  // INP - Interaction to Next Paint (2026 critical metric)
  onINP((metric: Metric) => {
    sendToAnalytics({
      name: 'INP',
      value: metric.value,
      id: metric.id,
      delta: metric.delta,
      entries: metric.entries,
      navigationType: metric.navigationType,
    });
  });

  // LCP - Largest Contentful Paint
  onLCP((metric: Metric) => {
    sendToAnalytics({
      name: 'LCP',
      value: metric.value,
      id: metric.id,
      delta: metric.delta,
      entries: metric.entries,
      navigationType: metric.navigationType,
    });
  });

  // CLS - Cumulative Layout Shift
  onCLS((metric: Metric) => {
    sendToAnalytics({
      name: 'CLS',
      value: metric.value,
      id: metric.id,
      delta: metric.delta,
      entries: metric.entries,
      navigationType: metric.navigationType,
    });
  });

  // FCP - First Contentful Paint
  onFCP((metric: Metric) => {
    sendToAnalytics({
      name: 'FCP',
      value: metric.value,
      id: metric.id,
      delta: metric.delta,
      entries: metric.entries,
      navigationType: metric.navigationType,
    });
  });

  // TTFB - Time to First Byte
  onTTFB((metric: Metric) => {
    sendToAnalytics({
      name: 'TTFB',
      value: metric.value,
      id: metric.id,
      delta: metric.delta,
      entries: metric.entries,
      navigationType: metric.navigationType,
    });
  });
}

// Hook for React components
export function useWebVitals() {
  if (typeof window !== 'undefined') {
    reportWebVitals();
  }
}
