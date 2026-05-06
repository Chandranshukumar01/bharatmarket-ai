import { useState, useEffect } from 'react';

/**
 * Edge Function Optimizer
 * Vercel Edge caching and performance optimization
 * Maximizes free tier usage through intelligent caching strategies
 */

interface CacheConfig {
  ttl: number; // Time to live in seconds
  staleWhileRevalidate: number; // Stale time in seconds
  tags: string[]; // Cache tags for invalidation
  varyHeaders: string[]; // Headers to vary cache on
}

interface EdgeMetrics {
  hits: number;
  misses: number;
  staleServed: number;
  averageResponseTime: number;
  cacheHitRatio: number;
}

class EdgeOptimizer {
  private static instance: EdgeOptimizer;
  private cacheConfigs: Map<string, CacheConfig> = new Map();
  private metrics: Map<string, EdgeMetrics> = new Map();
  private memoryCache: Map<string, { data: unknown; timestamp: number; config: CacheConfig }> = new Map();

  private constructor() {
    this.setupDefaultConfigs();
    this.setupMemoryCleanup();
  }

  static getInstance(): EdgeOptimizer {
    if (!EdgeOptimizer.instance) {
      EdgeOptimizer.instance = new EdgeOptimizer();
    }
    return EdgeOptimizer.instance;
  }

  /**
   * Configure caching for specific routes
   */
  configureRoute(routePattern: string, config: CacheConfig): void {
    this.cacheConfigs.set(routePattern, config);
  }

  /**
   * Get cache configuration for a route
   */
  getCacheConfig(url: string): CacheConfig | undefined {
    for (const [pattern, config] of this.cacheConfigs) {
      if (this.matchesPattern(url, pattern)) {
        return config;
      }
    }
    return undefined;
  }

  /**
   * Cache response data
   */
  async cacheResponse(cacheKey: string, data: unknown, config: CacheConfig): Promise<void> {
    try {
      // Store in memory cache
      this.memoryCache.set(cacheKey, {
        data,
        timestamp: Date.now(),
        config
      });

      // Also store in browser cache headers for Edge
      if (typeof window !== 'undefined') {
        // This would be handled by Edge functions in production
        // console.log(`Cached: ${cacheKey} (TTL: ${config.ttl}s)`);
      }
    } catch (error) {
      console.warn('Failed to cache response:', error);
    }
  }

  /**
   * Get cached response
   */
  async getCachedResponse(cacheKey: string): Promise<{ data: unknown; isStale: boolean } | null> {
    const cached = this.memoryCache.get(cacheKey);
    if (!cached) {
      this.incrementMetric(cacheKey, 'misses');
      return null;
    }

    const age = Date.now() - cached.timestamp;
    const isFresh = age < (cached.config.ttl * 1000);
    const isStaleButUsable = age < ((cached.config.ttl + cached.config.staleWhileRevalidate) * 1000);

    if (isFresh) {
      this.incrementMetric(cacheKey, 'hits');
      return { data: cached.data, isStale: false };
    } else if (isStaleButUsable) {
      this.incrementMetric(cacheKey, 'staleServed');
      return { data: cached.data, isStale: true };
    } else {
      // Expired cache
      this.memoryCache.delete(cacheKey);
      this.incrementMetric(cacheKey, 'misses');
      return null;
    }
  }

  /**
   * Invalidate cache by tag
   */
  invalidateByTag(tag: string): void {
    for (const [key, cached] of this.memoryCache) {
      if (cached.config.tags.includes(tag)) {
        this.memoryCache.delete(key);
      }
    }
  }

  /**
   * Get performance metrics
   */
  getMetrics(cacheKey?: string): EdgeMetrics | Record<string, EdgeMetrics> {
    if (cacheKey) {
      return this.metrics.get(cacheKey) || this.createEmptyMetrics();
    }

    const allMetrics: Record<string, EdgeMetrics> = {};
    for (const [key, metric] of this.metrics) {
      allMetrics[key] = { ...metric };
    }
    return allMetrics;
  }

  /**
   * Generate Edge Function headers
   */
  generateEdgeHeaders(config: CacheConfig, isStale: boolean = false): Headers {
    const headers = new Headers();

    if (isStale) {
      headers.set('Cache-Control', `public, max-age=${config.staleWhileRevalidate}, stale-while-revalidate=${config.ttl}`);
    } else {
      headers.set('Cache-Control', `public, max-age=${config.ttl}, stale-while-revalidate=${config.staleWhileRevalidate}`);
    }

    if (config.varyHeaders.length > 0) {
      headers.set('Vary', config.varyHeaders.join(', '));
    }

    return headers;
  }

  /**
   * Optimize API route for Edge caching
   */
  createEdgeOptimizedHandler<T extends (...args: unknown[]) => Promise<unknown>>(
    handler: T,
    routePattern: string
  ): (...args: Parameters<T>) => Promise<unknown> {
    return async (...args: Parameters<T>) => {
      const config = this.getCacheConfig(routePattern);
      if (!config) {
        return handler(...args);
      }

      // Generate cache key from request
      const cacheKey = this.generateCacheKey(args, config);

      // Try to get cached response
      const cached = await this.getCachedResponse(cacheKey);
      if (cached && !cached.isStale) {
        return cached.data;
      }

      // Execute handler
      const startTime = Date.now();
      const result = await handler(...args);
      const responseTime = Date.now() - startTime;

      // Cache the result
      await this.cacheResponse(cacheKey, result, config);
      this.updateAverageResponseTime(cacheKey, responseTime);

      return result;
    };
  }

  // Private methods
  private setupDefaultConfigs(): void {
    // Analytics dashboard data (5 minute cache)
    this.configureRoute('/analytics/metrics/*', {
      ttl: 300,
      staleWhileRevalidate: 60,
      tags: ['analytics', 'metrics'],
      varyHeaders: ['Authorization']
    });

    // Campaign history (10 minute cache)
    this.configureRoute('/history/*', {
      ttl: 600,
      staleWhileRevalidate: 120,
      tags: ['campaigns', 'history'],
      varyHeaders: ['Authorization']
    });

    // Static configuration data (1 hour cache)
    this.configureRoute('/api/config/*', {
      ttl: 3600,
      staleWhileRevalidate: 300,
      tags: ['config'],
      varyHeaders: []
    });

    // User profile data (2 minute cache)
    this.configureRoute('/api/user/profile', {
      ttl: 120,
      staleWhileRevalidate: 30,
      tags: ['user', 'profile'],
      varyHeaders: ['Authorization']
    });
  }

  private matchesPattern(url: string, pattern: string): boolean {
    // Simple pattern matching - could be enhanced with regex
    if (pattern.endsWith('*')) {
      const prefix = pattern.slice(0, -1);
      return url.startsWith(prefix);
    }
    return url === pattern;
  }

  private generateCacheKey(args: unknown[], config: CacheConfig): string {
    // Extract relevant parts from function arguments to create cache key
    try {
      const serializedArgs = JSON.stringify(args, (key, value) => {
        // Remove non-cacheable properties
        if (key === 'headers' || key === 'signal') return undefined;
        return value;
      });
      // console.log("Config tags for key gen:", config.tags);
      return `edge_cache_${btoa(encodeURIComponent(serializedArgs)).substring(0, 50)}`;
    } catch {
      return `edge_cache_${Math.random().toString(36).substring(2, 15)}`;
    }
  }

  private incrementMetric(cacheKey: string, metric: keyof EdgeMetrics): void {
    if (!this.metrics.has(cacheKey)) {
      this.metrics.set(cacheKey, this.createEmptyMetrics());
    }

    const metrics = this.metrics.get(cacheKey)!;
    if (metric === 'cacheHitRatio' || metric === 'averageResponseTime') return;

    metrics[metric] = (metrics[metric] as number) + 1;

    // Recalculate hit ratio
    const totalRequests = metrics.hits + metrics.misses + metrics.staleServed;
    metrics.cacheHitRatio = totalRequests > 0 ? metrics.hits / totalRequests : 0;
  }

  private updateAverageResponseTime(cacheKey: string, responseTime: number): void {
    if (!this.metrics.has(cacheKey)) {
      this.metrics.set(cacheKey, this.createEmptyMetrics());
    }

    const metrics = this.metrics.get(cacheKey)!;
    const currentAvg = metrics.averageResponseTime;
    const currentHits = metrics.hits;

    // Running average calculation
    metrics.averageResponseTime = currentAvg + (responseTime - currentAvg) / (currentHits + 1);
  }

  private createEmptyMetrics(): EdgeMetrics {
    return {
      hits: 0,
      misses: 0,
      staleServed: 0,
      averageResponseTime: 0,
      cacheHitRatio: 0
    };
  }

  private setupMemoryCleanup(): void {
    // Clean up expired cache entries every 5 minutes
    setInterval(() => {
      const now = Date.now();
      for (const [key, cached] of this.memoryCache) {
        const expiryTime = cached.timestamp + (cached.config.ttl + cached.config.staleWhileRevalidate) * 1000;
        if (now > expiryTime) {
          this.memoryCache.delete(key);
        }
      }
    }, 5 * 60 * 1000);
  }
}

export const edgeOptimizer = EdgeOptimizer.getInstance();

// Decorator for Edge-optimized API routes
export function EdgeOptimized(_ttl?: number, _tags: string[] = []) {
  return function (target: { constructor: { name: string } }, propertyKey: string, descriptor: PropertyDescriptor) {
    const originalMethod = descriptor.value;

    descriptor.value = edgeOptimizer.createEdgeOptimizedHandler(
      originalMethod,
      `/${target.constructor.name}/${propertyKey}`
    );

    return descriptor;
  };
}

// Hook for monitoring Edge performance
export function useEdgeMetrics(cacheKey?: string): EdgeMetrics | Record<string, EdgeMetrics> {
  const [metrics, setMetrics] = useState<EdgeMetrics | Record<string, EdgeMetrics>>(() =>
    edgeOptimizer.getMetrics(cacheKey)
  );

  useEffect(() => {
    const interval = setInterval(() => {
      setMetrics(edgeOptimizer.getMetrics(cacheKey));
    }, 5000); // Update every 5 seconds

    return () => clearInterval(interval);
  }, [cacheKey]);

  return metrics;
}
