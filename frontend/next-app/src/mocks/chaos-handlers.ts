/**
 * Chaos/Error Simulation Handlers
 * Test failure scenarios: timeouts, 500s, partial responses
 * Controlled via environment variables for deterministic testing
 */

import { http, HttpResponse, delay } from 'msw';

// Chaos configuration - controlled by env vars
const CHAOS_CONFIG = {
  // Enable chaos mode
  enabled: process.env.NEXT_PUBLIC_CHAOS_MODE === 'true',
  
  // Error injection rates (0-1)
  errorRate: parseFloat(process.env.NEXT_PUBLIC_CHAOS_ERROR_RATE || '0.1'),
  timeoutRate: parseFloat(process.env.NEXT_PUBLIC_CHAOS_TIMEOUT_RATE || '0.05'),
  slowResponseRate: parseFloat(process.env.NEXT_PUBLIC_CHAOS_SLOW_RATE || '0.2'),
};

// Deterministic chaos based on request ID or random
function shouldTrigger(rate: number): boolean {
  return Math.random() < rate;
}

// Error response generators
const errorResponses = {
  500: () => HttpResponse.json(
    { success: false, error: { code: 'INTERNAL_ERROR', message: 'Internal server error' } },
    { status: 500 }
  ),
  
  503: () => HttpResponse.json(
    { success: false, error: { code: 'SERVICE_UNAVAILABLE', message: 'Service temporarily unavailable' } },
    { status: 503 }
  ),
  
  429: () => HttpResponse.json(
    { success: false, error: { code: 'RATE_LIMITED', message: 'Too many requests' } },
    { status: 429, headers: { 'Retry-After': '5' } }
  ),
  
  timeout: () => new Promise(() => {}) as Promise<Response>, // Never resolves
};

export const chaosHandlers = [
  // Campaign generation with chaos injection
  http.post('*/api/v1/campaigns/generate/stream', async () => {
    if (!CHAOS_CONFIG.enabled) {
      return; // Pass through to normal handler
    }

    // Simulate timeout
    if (shouldTrigger(CHAOS_CONFIG.timeoutRate)) {
      console.log('[CHAOS] Injecting timeout for campaign generation');
      return errorResponses.timeout();
    }

    // Simulate 500 error
    if (shouldTrigger(CHAOS_CONFIG.errorRate)) {
      console.log('[CHAOS] Injecting 500 error for campaign generation');
      return errorResponses[500]();
    }

    // Simulate slow response
    if (shouldTrigger(CHAOS_CONFIG.slowResponseRate)) {
      console.log('[CHAOS] Injecting slow response (3s delay)');
      await delay(3000);
    }

    // Pass through (will fall through to next handler or real API)
    return;
  }),

  // Regular campaign generation endpoint
  http.post('*/api/v1/campaigns/generate', async () => {
    if (!CHAOS_CONFIG.enabled) {
      return;
    }

    if (shouldTrigger(CHAOS_CONFIG.errorRate)) {
      return errorResponses[503]();
    }

    return;
  }),

  // Analytics endpoints with chaos
  http.get('*/api/v1/analytics/*', async () => {
    if (!CHAOS_CONFIG.enabled) {
      return;
    }

    if (shouldTrigger(CHAOS_CONFIG.errorRate * 0.5)) {
      return errorResponses[429]();
    }

    if (shouldTrigger(CHAOS_CONFIG.slowResponseRate)) {
      await delay(2000);
    }

    return;
  }),

  // Health check - occasionally returns unhealthy
  http.get('*/health', async () => {
    if (!CHAOS_CONFIG.enabled) {
      return;
    }

    if (shouldTrigger(CHAOS_CONFIG.errorRate * 0.3)) {
      return HttpResponse.json(
        { status: 'unhealthy', service: 'bharatmarket-api', reason: 'high_latency' },
        { status: 503 }
      );
    }

    return;
  }),
];

// Export config for UI display
export { CHAOS_CONFIG };
