'use client';

/**
 * Mock Provider - Ensures MSW is initialized before rendering children
 * 
 * RACE CONDITION FIX:
 * This component blocks rendering until MSW worker.start() completes.
 * Without this, first API calls race with mock initialization.
 */

import { useState, useEffect, ReactNode } from 'react';
import { initMocks, areMocksReady, getMockStatus } from '../lib/mock-init';
import { Loader2, AlertCircle } from 'lucide-react';

interface MockProviderProps {
  children: ReactNode;
  fallback?: ReactNode;
}

export function MockProvider({ children, fallback }: MockProviderProps) {
  const [isReady, setIsReady] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    // Skip if not in mock mode
    if (process.env.NEXT_PUBLIC_API_MODE !== 'mock' && process.env.NODE_ENV !== 'development') {
      setIsReady(true);
      return;
    }

    // Check if already initialized (SSR may have done it)
    if (areMocksReady()) {
      setIsReady(true);
      return;
    }

    // Initialize mocks
    initMocks()
      .then(() => {
        setIsReady(true);
        console.log('[MockProvider] Mocks ready:', getMockStatus());
      })
      .catch((err) => {
        console.error('[MockProvider] Failed to initialize mocks:', err);
        setError(err);
        // Still render children - they'll use fallback data
        setIsReady(true);
      });
  }, []);

  // Show loading state while initializing
  if (!isReady) {
    if (fallback) {
      return <>{fallback}</>;
    }

    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="h-8 w-8 animate-spin text-orange-500" />
          <p className="text-sm text-muted-foreground">Initializing API mocks...</p>
        </div>
      </div>
    );
  }

  // Show error but still render children (they have their own error handling)
  if (error) {
    console.warn('[MockProvider] Rendering despite mock initialization error');
  }

  return <>{children}</>;
}
