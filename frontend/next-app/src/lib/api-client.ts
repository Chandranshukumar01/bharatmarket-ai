import { useAuth } from '@clerk/nextjs';

interface ApiClientConfig {
  baseURL: string;
  timeout?: number;
  retries?: number;
}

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

class ApiClient {
  private baseURL: string;
  private timeout: number;
  private retries: number;

  constructor(config: ApiClientConfig) {
    this.baseURL = config.baseURL;
    this.timeout = config.timeout || 30000;
    this.retries = config.retries || 3;
  }

  private async getToken(): Promise<string | null> {
    // This will be called from client components with useAuth
    return null;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {},
    token?: string
  ): Promise<T> {
    const url = `${this.baseURL}${endpoint}`;
    
    const config: RequestInit = {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...(token && { Authorization: `Bearer ${token}` }),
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

        // Handle empty responses
        const contentType = response.headers.get('content-type');
        if (contentType?.includes('application/json')) {
          return await response.json();
        }
        
        return null as T;
      } catch (error) {
        lastError = error as Error;
        
        // Don't retry on 4xx errors (client errors)
        if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
          throw error;
        }
        
        if (attempt < this.retries - 1) {
          const delayMs = Math.pow(2, attempt) * 1000;
          await this.delay(delayMs);
        }
      }
    }

    throw lastError;
  }

  private delay(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async get<T>(endpoint: string, token?: string, options?: RequestInit) {
    return this.request<T>(endpoint, { ...options, method: 'GET' }, token);
  }

  async post<T>(endpoint: string, body: unknown, token?: string, options?: RequestInit) {
    return this.request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: JSON.stringify(body),
    }, token);
  }

  async put<T>(endpoint: string, body: unknown, token?: string, options?: RequestInit) {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PUT',
      body: JSON.stringify(body),
    }, token);
  }

  async patch<T>(endpoint: string, body: unknown, token?: string, options?: RequestInit) {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PATCH',
      body: JSON.stringify(body),
    }, token);
  }

  async delete<T>(endpoint: string, token?: string, options?: RequestInit) {
    return this.request<T>(endpoint, { ...options, method: 'DELETE' }, token);
  }

  // Stream request for SSE endpoints
  async stream(
    endpoint: string,
    body: unknown,
    token?: string,
    options?: RequestInit
  ): Promise<Response> {
    const url = `${this.baseURL}${endpoint}`;
    
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeout);

    try {
      const response = await fetch(url, {
        ...options,
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token && { Authorization: `Bearer ${token}` }),
          ...options?.headers,
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new ApiError(
          errorData.message || `HTTP ${response.status}`,
          response.status,
          errorData.code,
          errorData
        );
      }

      return response;
    } catch (error) {
      clearTimeout(timeoutId);
      throw error;
    }
  }
}

// Create singleton instance
export const apiClient = new ApiClient({
  baseURL: process.env.NEXT_PUBLIC_API_URL || '',
  timeout: 30000,
  retries: 3,
});

// React hook for using API client with auth
export function useApiClient() {
  const { getToken } = useAuth();

  const authenticatedRequest = async <T,>(
    method: 'get' | 'post' | 'put' | 'patch' | 'delete',
    endpoint: string,
    body?: unknown
  ): Promise<T> => {
    const token = await getToken();
    
    switch (method) {
      case 'get':
        return apiClient.get<T>(endpoint, token || undefined);
      case 'post':
        return apiClient.post<T>(endpoint, body, token || undefined);
      case 'put':
        return apiClient.put<T>(endpoint, body, token || undefined);
      case 'patch':
        return apiClient.patch<T>(endpoint, body, token || undefined);
      case 'delete':
        return apiClient.delete<T>(endpoint, token || undefined);
      default:
        throw new Error(`Unsupported method: ${method}`);
    }
  };

  const streamRequest = async (
    endpoint: string,
    body: unknown
  ): Promise<Response> => {
    const token = await getToken();
    return apiClient.stream(endpoint, body, token || undefined);
  };

  return {
    get: <T,>(endpoint: string) => authenticatedRequest<T>('get', endpoint),
    post: <T,>(endpoint: string, body: unknown) => authenticatedRequest<T>('post', endpoint, body),
    put: <T,>(endpoint: string, body: unknown) => authenticatedRequest<T>('put', endpoint, body),
    patch: <T,>(endpoint: string, body: unknown) => authenticatedRequest<T>('patch', endpoint, body),
    delete: <T,>(endpoint: string) => authenticatedRequest<T>('delete', endpoint),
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
