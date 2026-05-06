import { useState, useEffect, useCallback } from 'react';

/**
 * Automated Data Cleanup System
 * Cron-based maintenance for optimal performance within free tier limits
 * Manages storage quotas and data lifecycle automatically
 */

interface CleanupRule {
  id: string;
  name: string;
  description: string;
  condition: CleanupCondition;
  action: CleanupAction;
  schedule: CleanupSchedule;
  enabled: boolean;
  lastRun?: string;
  nextRun?: string;
}

interface CleanupCondition {
  type: 'age' | 'size' | 'count' | 'custom';
  parameter: number | string | ((...args: unknown[]) => boolean);
  storageType: 'localStorage' | 'indexedDB' | 'cache' | 'analytics';
}

interface CleanupAction {
  type: 'delete' | 'archive' | 'compress' | 'notify';
  target: string;
  options?: Record<string, unknown>;
}

interface CleanupSchedule {
  type: 'interval' | 'daily' | 'weekly' | 'monthly' | 'custom';
  value: number | string;
  time?: string; // HH:MM format for time-based schedules
}

interface CleanupReport {
  ruleId: string;
  timestamp: string;
  itemsProcessed: number;
  spaceFreed: number; // in bytes
  success: boolean;
  error?: string;
}

class DataCleanupManager {
  private static instance: DataCleanupManager;
  private rules: Map<string, CleanupRule> = new Map();
  private reports: CleanupReport[] = [];
  private cleanupInterval: NodeJS.Timeout | null = null;
  private listeners: Array<(report: CleanupReport) => void> = [];

  private constructor() {
    if (typeof window !== 'undefined') {
      this.loadRulesFromStorage();
      this.setupDefaultRules();
      this.startCleanupScheduler();
    }
  }

  static getInstance(): DataCleanupManager {
    if (!DataCleanupManager.instance) {
      DataCleanupManager.instance = new DataCleanupManager();
    }
    return DataCleanupManager.instance;
  }

  /**
   * Add a new cleanup rule
   */
  addRule(rule: Omit<CleanupRule, 'id' | 'lastRun' | 'nextRun'>): string {
    const ruleId = this.generateRuleId();
    const newRule: CleanupRule = {
      ...rule,
      id: ruleId,
      lastRun: undefined,
      nextRun: this.calculateNextRun(rule.schedule)
    };

    this.rules.set(ruleId, newRule);
    this.saveRulesToStorage();
    return ruleId;
  }

  /**
   * Remove a cleanup rule
   */
  removeRule(ruleId: string): boolean {
    const success = this.rules.delete(ruleId);
    if (success) {
      this.saveRulesToStorage();
    }
    return success;
  }

  /**
   * Enable/disable a rule
   */
  setRuleEnabled(ruleId: string, enabled: boolean): boolean {
    const rule = this.rules.get(ruleId);
    if (rule) {
      rule.enabled = enabled;
      this.saveRulesToStorage();
      return true;
    }
    return false;
  }

  /**
   * Run cleanup manually
   */
  async runCleanup(ruleId?: string): Promise<CleanupReport[]> {
    const rulesToRun = ruleId
      ? [this.rules.get(ruleId)].filter(Boolean) as CleanupRule[]
      : Array.from(this.rules.values()).filter(rule => rule.enabled);

    const reports: CleanupReport[] = [];

    for (const rule of rulesToRun) {
      try {
        const report = await this.executeRule(rule);
        reports.push(report);
        this.reports.push(report);
        this.notifyListeners(report);
      } catch (error) {
        const errorReport: CleanupReport = {
          ruleId: rule.id,
          timestamp: new Date().toISOString(),
          itemsProcessed: 0,
          spaceFreed: 0,
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error'
        };
        reports.push(errorReport);
        this.reports.push(errorReport);
        this.notifyListeners(errorReport);
      }

      // Update last run time
      rule.lastRun = new Date().toISOString();
      rule.nextRun = this.calculateNextRun(rule.schedule);
    }

    this.saveRulesToStorage();
    this.trimReports();
    return reports;
  }

  /**
   * Get cleanup reports
   */
  getReports(limit: number = 50): CleanupReport[] {
    return this.reports
      .slice(-limit)
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());
  }

  /**
   * Get storage usage statistics
   */
  async getStorageStats(): Promise<Record<string, { used: number; limit: number; percentage: number }>> {
    const stats: Record<string, { used: number; limit: number; percentage: number }> = {};

    // LocalStorage stats
    try {
      let localStorageSize = 0;
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (key) {
          const value = localStorage.getItem(key);
          if (value) {
            localStorageSize += value.length * 2; // UTF-16 chars = 2 bytes each
          }
        }
      }
      const limit = 5 * 1024 * 1024;
      stats.localStorage = {
        used: localStorageSize,
        limit: limit,
        percentage: limit > 0 ? (localStorageSize / limit) * 100 : 0
      };
    } catch {
      stats.localStorage = { used: 0, limit: 5 * 1024 * 1024, percentage: 0 };
    }

    // Cache stats (approximate)
    try {
      const cacheKeys = await caches.keys();
      let cacheSize = 0;
      for (const key of cacheKeys) {
        const cache = await caches.open(key);
        const requests = await cache.keys();
        cacheSize += requests.length * 1024; // Rough estimate
      }
      stats.cache = {
        used: cacheSize,
        limit: 100 * 1024 * 1024,
        percentage: (100 * 1024 * 1024) > 0 ? (cacheSize / (100 * 1024 * 1024)) * 100 : 0
      };
    } catch {
      stats.cache = { used: 0, limit: 100 * 1024 * 1024, percentage: 0 };
    }

    return stats;
  }

  /**
   * Subscribe to cleanup reports
   */
  subscribe(listener: (report: CleanupReport) => void): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  // Private methods
  private async executeRule(rule: CleanupRule): Promise<CleanupReport> {
    let itemsProcessed = 0;
    let spaceFreed = 0;

    switch (rule.condition.storageType) {
      case 'localStorage':
        const localStorageResult = await this.cleanupLocalStorage(rule.condition);
        itemsProcessed = localStorageResult.items;
        spaceFreed = localStorageResult.space;
        break;

      case 'cache':
        const cacheResult = await this.cleanupCache(rule.condition);
        itemsProcessed = cacheResult.items;
        spaceFreed = cacheResult.space;
        break;

      case 'analytics':
        const analyticsResult = await this.cleanupAnalytics(rule.condition);
        itemsProcessed = analyticsResult.items;
        spaceFreed = analyticsResult.space;
        break;
    }

    return {
      ruleId: rule.id,
      timestamp: new Date().toISOString(),
      itemsProcessed,
      spaceFreed,
      success: true
    };
  }

  private async cleanupLocalStorage(condition: CleanupCondition): Promise<{ items: number; space: number }> {
    let itemsRemoved = 0;
    let spaceFreed = 0;
    const keysToRemove: string[] = [];

    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (!key) continue;

      const value = localStorage.getItem(key);
      if (!value) continue;

      let shouldRemove = false;

      switch (condition.type) {
        case 'age':
          // Check if item has timestamp metadata
          try {
            const item = JSON.parse(value);
            if (item._timestamp) {
              const age = Date.now() - new Date(item._timestamp).getTime();
              shouldRemove = age > ((condition.parameter as number) * 24 * 60 * 60 * 1000);
            }
          } catch {
            // If not parseable, check key patterns
            const agePatterns = ['temp_', 'cache_', 'old_'];
            shouldRemove = agePatterns.some(pattern => key.startsWith(pattern));
          }
          break;

        case 'size':
          shouldRemove = value.length > (condition.parameter as number);
          break;

        case 'custom':
          // Custom cleanup logic
          if (typeof condition.parameter === 'function') {
            shouldRemove = (condition.parameter as (key: string, value: string) => boolean)(key, value);
          }
          break;
      }

      if (shouldRemove) {
        keysToRemove.push(key);
        spaceFreed += value.length;
      }
    }

    // Remove items
    keysToRemove.forEach(key => {
      localStorage.removeItem(key);
      itemsRemoved++;
    });

    return { items: itemsRemoved, space: spaceFreed };
  }

  private async cleanupCache(condition: CleanupCondition): Promise<{ items: number; space: number }> {
    try {
      const cacheNames = await caches.keys();
      let itemsRemoved = 0;
      let spaceFreed = 0;

      for (const cacheName of cacheNames) {
        const cache = await caches.open(cacheName);
        const requests = await cache.keys();

        for (const request of requests) {
          let shouldRemove = false;

          switch (condition.type) {
            case 'age':
              // Check request timestamp
              const timestampHeader = request.headers.get('x-cache-timestamp');
              const timestamp = timestampHeader ? new Date(timestampHeader).getTime() : Date.now();
              const age = Date.now() - timestamp;
              shouldRemove = age > ((condition.parameter as number) * 24 * 60 * 60 * 1000);
              break;

            case 'custom':
              if (typeof condition.parameter === 'function') {
                shouldRemove = (condition.parameter as (req: Request) => boolean)(request);
              }
              break;
          }

          if (shouldRemove) {
            await cache.delete(request);
            itemsRemoved++;
            // Estimate space freed (rough approximation)
            spaceFreed += 1024;
          }
        }
      }

      return { items: itemsRemoved, space: spaceFreed };
    } catch (error) {
      console.warn('Cache cleanup failed:', error);
      return { items: 0, space: 0 };
    }
  }

  private async cleanupAnalytics(condition: CleanupCondition): Promise<{ items: number; space: number }> {
    // Clean up old analytics data
    try {
      const analyticsKeys = Object.keys(localStorage).filter(key =>
        key.startsWith('analytics:') || key.startsWith('campaign_history:')
      );

      let itemsRemoved = 0;
      let spaceFreed = 0;

      for (const key of analyticsKeys) {
        const value = localStorage.getItem(key);
        if (!value) continue;

        let shouldRemove = false;

        switch (condition.type) {
          case 'age':
            try {
              const data = JSON.parse(value);
              const timestamp = data.timestamp || data.createdAt;
              if (timestamp) {
                const age = Date.now() - new Date(timestamp).getTime();
                shouldRemove = age > ((condition.parameter as number) * 24 * 60 * 60 * 1000);
              }
            } catch {
              shouldRemove = true; // Remove unparseable data
            }
            break;
        }

        if (shouldRemove) {
          localStorage.removeItem(key);
          itemsRemoved++;
          spaceFreed += value.length;
        }
      }

      return { items: itemsRemoved, space: spaceFreed };
    } catch (error) {
      console.warn('Analytics cleanup failed:', error);
      return { items: 0, space: 0 };
    }
  }

  private setupDefaultRules(): void {
    // Remove localStorage items older than 30 days
    this.addRule({
      name: 'Old LocalStorage Cleanup',
      description: 'Remove localStorage items older than 30 days',
      condition: {
        type: 'age',
        parameter: 30,
        storageType: 'localStorage'
      },
      action: {
        type: 'delete',
        target: 'all'
      },
      schedule: {
        type: 'daily',
        value: 1,
        time: '02:00'
      },
      enabled: true
    });

    // Clean cache items older than 7 days
    this.addRule({
      name: 'Cache Expiration',
      description: 'Remove cached items older than 7 days',
      condition: {
        type: 'age',
        parameter: 7,
        storageType: 'cache'
      },
      action: {
        type: 'delete',
        target: 'all'
      },
      schedule: {
        type: 'daily',
        value: 1,
        time: '03:00'
      },
      enabled: true
    });

    // Clean analytics data older than 90 days
    this.addRule({
      name: 'Analytics Data Archival',
      description: 'Archive analytics data older than 90 days',
      condition: {
        type: 'age',
        parameter: 90,
        storageType: 'analytics'
      },
      action: {
        type: 'archive',
        target: 'external',
        options: { compress: true }
      },
      schedule: {
        type: 'weekly',
        value: 1,
        time: '04:00'
      },
      enabled: true
    });
  }

  private startCleanupScheduler(): void {
    if (typeof window === 'undefined') return;
    // Run cleanup every hour to check schedules
    this.cleanupInterval = setInterval(async () => {
      const now = new Date();
      const rulesToRun: CleanupRule[] = [];

      for (const rule of this.rules.values()) {
        if (!rule.enabled || !rule.nextRun) continue;

        const nextRun = new Date(rule.nextRun);
        if (now >= nextRun) {
          rulesToRun.push(rule);
        }
      }

      if (rulesToRun.length > 0) {
        await this.runCleanup();
      }
    }, 60 * 60 * 1000); // Every hour
  }

  private calculateNextRun(schedule: CleanupSchedule): string {
    const now = new Date();

    switch (schedule.type) {
      case 'daily':
        const tomorrow = new Date(now);
        tomorrow.setDate(tomorrow.getDate() + 1);
        if (schedule.time) {
          const [hours, minutes] = schedule.time.split(':').map(Number);
          tomorrow.setHours(hours, minutes, 0, 0);
        }
        return tomorrow.toISOString();

      case 'weekly':
        const nextWeek = new Date(now);
        nextWeek.setDate(nextWeek.getDate() + 7);
        if (schedule.time) {
          const [hours, minutes] = schedule.time.split(':').map(Number);
          nextWeek.setHours(hours, minutes, 0, 0);
        }
        return nextWeek.toISOString();

      case 'interval':
        const intervalMs = (schedule.value as number) * 60 * 60 * 1000; // Convert hours to ms
        return new Date(now.getTime() + intervalMs).toISOString();

      default:
        return new Date(now.getTime() + 24 * 60 * 60 * 1000).toISOString(); // Default to 24 hours
    }
  }

  private generateRuleId(): string {
    return `cleanup_${Date.now()}_${Math.random().toString(36).substring(2, 11)}`;
  }

  private trimReports(): void {
    // Keep only last 100 reports
    if (this.reports.length > 100) {
      this.reports = this.reports.slice(-100);
    }
  }

  private loadRulesFromStorage(): void {
    try {
      const saved = localStorage.getItem('cleanup_rules');
      if (saved) {
        const parsed = JSON.parse(saved);
        Object.entries(parsed).forEach(([id, rule]) => {
          this.rules.set(id, rule as CleanupRule);
        });
      }
    } catch (error) {
      console.warn('Failed to load cleanup rules:', error);
    }
  }

  private saveRulesToStorage(): void {
    try {
      const data = Object.fromEntries(this.rules);
      localStorage.setItem('cleanup_rules', JSON.stringify(data));
    } catch (error) {
      console.warn('Failed to save cleanup rules:', error);
    }
  }

  private notifyListeners(report: CleanupReport): void {
    this.listeners.forEach(listener => listener(report));
  }

  // Cleanup on destroy
  destroy(): void {
    if (this.cleanupInterval) {
      clearInterval(this.cleanupInterval);
    }
  }
}

export const dataCleanupManager = DataCleanupManager.getInstance();

// React hook for cleanup management
export function useDataCleanup(): {
  reports: CleanupReport[];
  storageStats: Record<string, { used: number; limit: number; percentage: number }>;
  isLoading: boolean;
  runCleanup: (ruleId?: string) => Promise<void>;
} {
  const [reports, setReports] = useState<CleanupReport[]>(() => dataCleanupManager.getReports());
  const [storageStats, setStorageStats] = useState<Record<string, { used: number; limit: number; percentage: number }>>({});
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const manager = dataCleanupManager;

    manager.getStorageStats().then(stats => {
            setStorageStats(stats);
            setIsLoading(false);
    });

    // Subscribe to updates
    const unsubscribe = manager.subscribe((report) => {
      setReports((prev: CleanupReport[]) => [...prev, report].slice(-50));
      manager.getStorageStats().then(stats => setStorageStats(stats));
    });

    // Update stats periodically
    const statsInterval = setInterval(() => {
      manager.getStorageStats().then(stats => setStorageStats(stats));
    }, 30000); // Every 30 seconds

    return () => {
      unsubscribe();
      clearInterval(statsInterval);
    };
  }, []);

  const runCleanup = useCallback(async (ruleId?: string) => {
    setIsLoading(true);
    await dataCleanupManager.runCleanup(ruleId);
    setIsLoading(false);
  }, []);

  return {
    reports,
    storageStats,
    isLoading,
    runCleanup
  };
}
