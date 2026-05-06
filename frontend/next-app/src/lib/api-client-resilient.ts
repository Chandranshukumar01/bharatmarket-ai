import { useAuth } from '@clerk/nextjs';
import { getMockStatus } from './mock-init';
import {
  CampaignGenerationRequestSchema,
  CampaignResultSchema,
  AnalyticsOverviewSchema,
  type CampaignGenerationRequest,
  type CampaignResult,
  type AnalyticsOverview
} from './api-contract';
import { z } from 'zod';

interface ApiClientConfig {
  baseURL: string;
  timeout?: number;
  retries?: number;
  strictValidation?: boolean;  // HARD FAIL on schema mismatch
}

// Observability: Track API usage
export const apiMetrics = {
  totalRequests: 0,
  successfulRequests: 0,
  failedRequests: 0,
  fallbackUsed: 0,
  mockRequests: 0,
  realRequests: 0,
  errors: [] as Array<{ endpoint: string; error: string; timestamp: number }>,

  logRequest(endpoint: string, method: string, isMock: boolean) {
    this.totalRequests++;
    if (isMock) {
      this.mockRequests++;
    } else {
      this.realRequests++;
    }

    if (process.env.NEXT_PUBLIC_MSW_DEBUG === 'true') {
      console.log(`[API] ${method} ${endpoint} (${isMock ? 'mock' : 'real'})`);
    }
  },

  logSuccess() {
    this.successfulRequests++;
  },

  logFailure(endpoint: string, error: string) {
    this.failedRequests++;
    this.errors.push({ endpoint, error, timestamp: Date.now() });

    // Keep only last 100 errors
    if (this.errors.length > 100) {
      this.errors.shift();
    }
  },

  logFallback() {
    this.fallbackUsed++;
    console.warn('[API] Fallback data used');
  },

  getStats() {
    return {
      ...this,
      successRate: this.totalRequests > 0
        ? (this.successfulRequests / this.totalRequests * 100).toFixed(1) + '%'
        : 'N/A',
      mockUsage: this.totalRequests > 0
        ? (this.mockRequests / this.totalRequests * 100).toFixed(1) + '%'
        : 'N/A',
    };
  }
};

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public code?: string,
    public data?: unknown
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

interface FallbackCampaignValues {
    festival: string;
    business_type: string;
    city: string;
    languages: string[];
    [key: string]: unknown;
}

// Fallback campaign data for when API fails
const fallbackCampaign = (values: FallbackCampaignValues): CampaignResult => ({
  id: crypto.randomUUID(),
  results: values.languages.map((lang: string) => ({
    language: lang,
    content: `[Fallback] Campaign for ${values.festival} - ${values.business_type} in ${values.city}`,
    headline: `${values.festival} Special Offer`,
    call_to_action: 'Shop Now',
    estimated_reach: 10000,
    confidence_score: 0.75
  })),
  status: 'completed',
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  ...values
} as unknown as CampaignResult);

class ApiClient {
  private baseURL: string;
  private timeout: number;
  private retries: number;
  private strictValidation: boolean;

  constructor(config: ApiClientConfig) {
    this.baseURL = config.baseURL;
    this.timeout = config.timeout || 30000;
    this.retries = config.retries || 3;
    this.strictValidation = config.strictValidation ?? true;  // Default to strict
  }

  // STRICT validation - hard fail on schema mismatch
  private validateResponse<T>(schema: z.ZodType<T>, data: unknown, endpoint: string): T {
    if (!this.strictValidation) {
      return data as T;
    }

    const result = schema.safeParse(data);
    if (!result.success) {
      const error = new ApiError(
        `Contract violation on ${endpoint}: ${result.error.message}`,
        422,
        'SCHEMA_MISMATCH',
        result.error.issues
      );
      console.error('[API] Schema mismatch:', {
        endpoint,
        issues: result.error.issues,
        received: data
      });
      throw error;
    }
    return result.data;
  }

  private async requestWithFallback<T>(
    endpoint: string,
    options: RequestInit = {},
    fallbackData?: T,
    token?: string
  ): Promise<T> {
    const url = `${this.baseURL}${endpoint}`;
    const method = options.method || 'GET';
    const isMock = getMockStatus().initialized;

    // Log request start
    apiMetrics.logRequest(endpoint, method, isMock);

    const config: RequestInit = {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? {
          'Authorization': `Bearer ${token}`,
          'x-auth-token': `Bearer ${token}`
        } : {}),
        ...(process.env.NEXT_PUBLIC_E2E_TEST === 'true' && { 'x-test-token': 'mock_secret_token_for_testing_purposes' }),
        ...options.headers,
      },
    };

    let lastError: Error | null = null;

    for (let attempt = 0; attempt < this.retries; attempt++) {
      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), this.timeout);

        const response = await fetch(url, {
          ...config,
          signal: controller.signal,
        });

        clearTimeout(timeoutId);

        if (!response.ok) {
          const errorData = await response.json().catch(() => ({}));
          throw new ApiError(
            errorData.message || errorData.detail || `HTTP ${response.status}: ${response.statusText}`,
            response.status,
            errorData.code,
            errorData
          );
        }

        // Log success
        apiMetrics.logSuccess();

        const contentType = response.headers.get('content-type');
        if (contentType?.includes('application/json')) {
          return await response.json();
        }

        return null as T;
      } catch (error) {
        lastError = error as Error;
        apiMetrics.logFailure(endpoint, error instanceof Error ? error.message : String(error));

        // Don't retry on 4xx errors
        if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
          throw error;
        }

        if (attempt < this.retries - 1) {
          const delayMs = Math.pow(2, attempt) * 1000;
          await this.delay(delayMs);
        }
      }
    }

    // All retries exhausted - use fallback if provided
    if (fallbackData !== undefined) {
      apiMetrics.logFallback();
      return fallbackData;
    }

    throw lastError;
  }

  private delay(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  // Typed methods with strict validation
  async getCampaigns(token?: string, fallbackData?: CampaignResult[]) {
    const data = await this.requestWithFallback<CampaignResult[]>(
      '/campaigns',
      { method: 'GET' },
      fallbackData,
      token
    );
    // Validate each campaign in list
    return data?.map((item: CampaignResult) => this.validateResponse(CampaignResultSchema, item, '/campaigns'));
  }

  async generateCampaign(
    body: CampaignGenerationRequest,
    token?: string,
    fallbackData?: CampaignResult
  ) {
    // Validate request
    const validatedBody = CampaignGenerationRequestSchema.parse(body);

    const data = await this.requestWithFallback<CampaignResult>(
      '/campaigns/generate',
      { method: 'POST', body: JSON.stringify(validatedBody) },
      fallbackData,
      token
    );

    return this.validateResponse(CampaignResultSchema, data, '/campaigns/generate');
  }

  async getAnalytics(token?: string, fallbackData?: AnalyticsOverview) {
    const data = await this.requestWithFallback<AnalyticsOverview>(
      '/analytics/overview',
      { method: 'GET' },
      fallbackData,
      token
    );
    return this.validateResponse(AnalyticsOverviewSchema, data, '/analytics/overview');
  }

  // Generic methods (for backward compat)
  async get<T>(endpoint: string, token?: string, fallbackData?: T) {
    return this.requestWithFallback<T>(endpoint, { method: 'GET' }, fallbackData, token);
  }

  async post<T>(endpoint: string, body: unknown, token?: string, fallbackData?: T) {
    return this.requestWithFallback<T>(endpoint, {
      method: 'POST',
      body: JSON.stringify(body),
    }, fallbackData, token);
  }

  // Stream request with fallback support
  async stream(
    endpoint: string,
    body: unknown,
    token?: string,
    fallbackGenerator?: () => Response
  ): Promise<Response> {
    const url = `${this.baseURL}${endpoint}`;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? {
            'Authorization': `Bearer ${token}`,
            'x-auth-token': `Bearer ${token}`
          } : {}),
          ...(process.env.NEXT_PUBLIC_E2E_TEST === 'true' && { 'x-test-token': 'mock_secret_token_for_testing_purposes' }),
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        throw new ApiError(`HTTP ${response.status}`, response.status);
      }

      return response;
    } catch (error) {
      clearTimeout(timeoutId);

      // Return fallback generator if provided
      if (fallbackGenerator) {
        console.warn('[API] Using fallback stream response');
        return fallbackGenerator();
      }

      throw error;
    }
  }
}

// Validate API URL at startup
const apiUrl = process.env.NEXT_PUBLIC_API_URL;
if (!apiUrl && process.env.NODE_ENV !== 'test') {
  console.warn(
    'NEXT_PUBLIC_API_URL is not defined. ' +
    'API calls will fail unless mocks are enabled.'
  );
}

// Create singleton instance
export const apiClient = new ApiClient({
  baseURL: apiUrl || 'http://localhost:8000/api/v1',
  timeout: 30000,
  retries: 3,
  strictValidation: process.env.NEXT_PUBLIC_STRICT_VALIDATION === 'true',
});

// HYBRID MODE configuration
export const HYBRID_CONFIG = {
  // Which endpoints should use real API vs mocks
  // Format: { endpointPattern: 'mock' | 'real' }
  mode: (process.env.NEXT_PUBLIC_HYBRID_CONFIG ?
    JSON.parse(process.env.NEXT_PUBLIC_HYBRID_CONFIG) :
    {}
  ) as Record<string, 'mock' | 'real'>,

  // Check if endpoint should use real API
  shouldUseReal(endpoint: string): boolean {
    // Check for exact match
    if (this.mode[endpoint] === 'real') return true;
    if (this.mode[endpoint] === 'mock') return false;

    // Check for pattern match
    for (const [pattern, mode] of Object.entries(this.mode)) {
      if (endpoint.includes(pattern)) {
        return mode === 'real';
      }
    }

    // Default: use global API_MODE
    return process.env.NEXT_PUBLIC_API_MODE === 'real';
  }
};

// React hook for using API client with auth and fallback support
export function useApiClient() {
  const { getToken } = useAuth();

  const getAuthToken = async () => {
    if (process.env.NEXT_PUBLIC_E2E_TEST === 'true') {
      return "mock-token";
    }
    return await getToken();
  };

  const authenticatedRequest = async <T,>(
    method: 'get' | 'post' | 'put' | 'patch' | 'delete',
    endpoint: string,
    body?: unknown,
    fallbackData?: T
  ): Promise<T> => {
    const token = await getAuthToken();

    switch (method) {
      case 'get':
        return apiClient.get<T>(endpoint, token || undefined, fallbackData);
      case 'post':
        return apiClient.post<T>(endpoint, body, token || undefined, fallbackData);
      default:
        throw new Error(`Unsupported method: ${method}`);
    }
  };

  const streamRequest = async (
    endpoint: string,
    body: unknown,
    fallbackGenerator?: () => Response
  ): Promise<Response> => {
    const token = await getAuthToken();
    return apiClient.stream(endpoint, body, token || undefined, fallbackGenerator);
  };

  return {
    get: <T,>(endpoint: string, fallback?: T) => authenticatedRequest<T>('get', endpoint, undefined, fallback),
    post: <T,>(endpoint: string, body: unknown, fallback?: T) => authenticatedRequest<T>('post', endpoint, body, fallback),
    stream: streamRequest,
  };
}

// Type-safe API endpoints
export const API_ENDPOINTS = {
  campaigns: {
    generate: '/campaigns/generate',
    generateStream: '/campaigns/generate/stream',
    list: '/campaigns',
    get: (id: string) => `/campaigns/${id}`,
    update: (id: string) => `/campaigns/${id}`,
    delete: (id: string) => `/campaigns/${id}`,
  },
  analytics: {
    overview: '/analytics/overview',
    roi: '/analytics/roi',
    insights: '/analytics/insights',
  },
  health: '/health',
} as const;

export { fallbackCampaign };
