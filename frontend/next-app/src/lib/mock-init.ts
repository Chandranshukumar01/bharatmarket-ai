/**
 * Mock Service Worker initialization
 * Must be called BEFORE any network requests are made
 *
 * RACE CONDITION PREVENTION:
 * - This function MUST be awaited before rendering components that make API calls
 * - In browser, worker.start() must complete before any fetch() calls
 * - In SSR, server.listen() must complete before any server-side fetch()
 */

import { CHAOS_CONFIG, chaosHandlers } from '../mocks/chaos-handlers';

// Track mock status for observability
export const mockStatus = {
  initialized: false,
  mode: 'none' as 'none' | 'server' | 'browser',
  startTime: 0,
  error: null as Error | null,
};

export async function initMocks() {
  // Prevent double initialization
  if (mockStatus.initialized) {
    console.log('[MSW] Already initialized');
    return;
  }

  // Only enable mocks in development or when explicitly set
  if (process.env.NEXT_PUBLIC_API_MODE !== 'mock' && process.env.NODE_ENV !== 'development') {
    mockStatus.mode = 'none';
    return;
  }

  mockStatus.startTime = Date.now();

  try {
    if (typeof window === 'undefined') {
      // Server-side: use node mocks
      const { server } = await import('../mocks/server');

      // Add chaos handlers if enabled
      if (CHAOS_CONFIG.enabled) {
        server.use(...chaosHandlers);
        console.log('[MSW] Chaos mode enabled:', CHAOS_CONFIG);
      }

      server.listen({
        onUnhandledRequest: (req: { url: string }, print: { warning: () => void }) => {
          // Log unhandled requests for debugging
          if (process.env.NEXT_PUBLIC_MSW_DEBUG === 'true') {
            console.log('[MSW] Unhandled request:', req.url);
            print.warning();
          }
        }
      });

      mockStatus.mode = 'server';
      mockStatus.initialized = true;
      console.log(`[MSW] Server mocks enabled (${Date.now() - mockStatus.startTime}ms)`);
    } else {
      // Client-side: use browser mocks
      const { worker } = await import('../mocks/browser');

      // Add chaos handlers if enabled
      if (CHAOS_CONFIG.enabled) {
        worker.use(...chaosHandlers);
        console.log('[MSW] Chaos mode enabled:', CHAOS_CONFIG);
      }

      await worker.start({
        onUnhandledRequest: (req: { url: string }, print: { warning: () => void }) => {
          if (process.env.NEXT_PUBLIC_MSW_DEBUG === 'true') {
            console.log('[MSW] Unhandled request:', req.url);
            print.warning();
          }
        },
        quiet: process.env.NEXT_PUBLIC_MSW_DEBUG !== 'true'
      });

      mockStatus.mode = 'browser';
      mockStatus.initialized = true;
      console.log(`[MSW] Browser mocks enabled (${Date.now() - mockStatus.startTime}ms)`);
    }
  } catch (err) {
    mockStatus.error = err as Error;
    console.error('[MSW] Failed to initialize mocks:', err);
    throw err;
  }
}

// Check if mocks are ready
export function areMocksReady(): boolean {
  return mockStatus.initialized;
}

// Get mock status for debugging
export function getMockStatus() {
  return { ...mockStatus };
}
