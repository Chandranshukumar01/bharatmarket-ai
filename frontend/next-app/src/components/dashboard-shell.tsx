'use client';

import { useEffect } from 'react';

// Smart Warm-up: Silently wake up the Render backend when dashboard loads
function useSmartWarmup() {
  useEffect(() => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL;
    if (!apiUrl) return; // Guard against undefined environment variable
    
    // Fire-and-forget ping to health endpoint
    fetch(`${apiUrl}/health`, {
      method: 'GET',
      mode: 'no-cors', // Don't care about response, just waking it up
    }).catch(() => {
      // Silently fail - warm-up is best-effort
      console.log('Warm-up ping dispatched');
    });
  }, []);
}

// Web Vitals reporting
function useWebVitalsReporting() {
  useEffect(() => {
    // Dynamically import to avoid SSR issues
    import('@/lib/vitals').then(({ reportWebVitals }) => {
      reportWebVitals();
    });
  }, []);
}

interface DashboardShellProps {
  children: React.ReactNode;
}

export function DashboardShell({ children }: DashboardShellProps) {
  useSmartWarmup();
  useWebVitalsReporting();

  return <>{children}</>;
}
