"use client";
import { useState, useEffect, useCallback } from 'react';


/**
 * A/B Testing Framework
 * Statistical campaign variant testing with significance calculations
 * Optimized for Vercel free tier constraints
 */

interface TestVariant {
  id: string;
  name: string;
  description: string;
  config: Record<string, unknown>;
  impressions: number;
  conversions: number;
  conversionRate: number;
  createdAt: string;
}

interface ABTest {
  id: string;
  name: string;
  description: string;
  status: 'draft' | 'running' | 'completed' | 'paused';
  startDate: string;
  endDate?: string;
  variants: TestVariant[];
  metric: 'conversion_rate' | 'cultural_score' | 'roi' | 'engagement';
  minimumSampleSize: number;
  significanceLevel: number; // 0.05 for 95% confidence
  winner?: string;
  results?: ABTestResults;
}

interface ABTestResults {
  winningVariant?: string;
  confidenceInterval: [number, number];
  pValue: number;
  statisticalPower: number;
  significance: boolean;
  recommendations: string[];
}

class ABTestingFramework {
  private static instance: ABTestingFramework;
  private tests: Map<string, ABTest> = new Map();
  private activeTests: Set<string> = new Set();
  private listeners: Array<(testId: string, results: ABTestResults) => void> = [];

  private constructor() {
    if (typeof window !== 'undefined') {
      this.loadTestsFromStorage();
      this.setupAutoAnalysis();
    }
  }

  static getInstance(): ABTestingFramework {
    if (!ABTestingFramework.instance) {
      ABTestingFramework.instance = new ABTestingFramework();
    }
    return ABTestingFramework.instance;
  }

  /**
   * Create a new A/B test
   */
  createTest(config: Omit<ABTest, 'id' | 'variants' | 'status' | 'results'>): string {
    const testId = this.generateTestId();
    const test: ABTest = {
      ...config,
      id: testId,
      status: 'draft',
      variants: [],
      results: undefined
    };

    this.tests.set(testId, test);
    this.saveTestsToStorage();

    return testId;
  }

  /**
   * Add variant to test
   */
  addVariant(testId: string, variantConfig: Omit<TestVariant, 'id' | 'impressions' | 'conversions' | 'conversionRate'>): string {
    const test = this.tests.get(testId);
    if (!test) throw new Error('Test not found');

    const variantId = this.generateVariantId();
    const variant: TestVariant = {
      ...variantConfig,
      id: variantId,
      impressions: 0,
      conversions: 0,
      conversionRate: 0
    };

    test.variants.push(variant);
    this.saveTestsToStorage();

    return variantId;
  }

  /**
   * Start A/B test
   */
  startTest(testId: string): void {
    const test = this.tests.get(testId);
    if (!test) throw new Error('Test not found');
    if (test.variants.length < 2) throw new Error('Need at least 2 variants');

    test.status = 'running';
    test.startDate = new Date().toISOString();
    this.activeTests.add(testId);

    this.saveTestsToStorage();
    this.notifyTestStart(testId);
  }

  /**
   * Record impression for variant
   */
  recordImpression(testId: string, variantId: string): void {
    const test = this.tests.get(testId);
    if (!test || test.status !== 'running') return;

    const variant = test.variants.find(v => v.id === variantId);
    if (variant) {
      variant.impressions++;
      this.updateConversionRate(variant);
      this.checkStatisticalSignificance(testId);
      this.saveTestsToStorage();
    }
  }

  /**
   * Record conversion for variant
   */
  recordConversion(testId: string, variantId: string): void {
    const test = this.tests.get(testId);
    if (!test || test.status !== 'running') return;

    const variant = test.variants.find(v => v.id === variantId);
    if (variant) {
      variant.conversions++;
      this.updateConversionRate(variant);
      this.checkStatisticalSignificance(testId);
      this.saveTestsToStorage();
    }
  }

  /**
   * Analyze test results
   */
  analyzeTest(testId: string): ABTestResults | null {
    const test = this.tests.get(testId);
    if (!test || test.variants.length < 2) return null;

    const control = test.variants[0]; // First variant as control
    const variants = test.variants.slice(1); // Remaining as treatments

    let bestVariant = control;
    let bestPValue = 1;

    // Compare each variant against control
    variants.forEach(variant => {
      const pValue = this.calculatePValue(control, variant);
      if (pValue < bestPValue && variant.conversionRate > control.conversionRate) {
        bestPValue = pValue;
        bestVariant = variant;
      }
    });

    // Calculate confidence interval for best variant
    const confidenceInterval = this.calculateConfidenceInterval(bestVariant);
    const significance = bestPValue < test.significanceLevel;
    const statisticalPower = this.calculateStatisticalPower(test);

    const results: ABTestResults = {
      winningVariant: significance ? bestVariant.id : undefined,
      confidenceInterval,
      pValue: bestPValue,
      statisticalPower,
      significance,
      recommendations: this.generateRecommendations(test, bestVariant, significance)
    };

    test.results = results;
    if (significance && bestVariant.id !== control.id) {
      test.winner = bestVariant.id;
    }

    this.saveTestsToStorage();
    this.notifyTestResults(testId, results);

    return results;
  }

  /**
   * Get test by ID
   */
  getTest(testId: string): ABTest | undefined {
    return this.tests.get(testId);
  }

  /**
   * Get all tests
   */
  getAllTests(): ABTest[] {
    return Array.from(this.tests.values());
  }

  /**
   * Get active tests
   */
  getActiveTests(): ABTest[] {
    return Array.from(this.activeTests)
      .map(id => this.tests.get(id))
      .filter(Boolean) as ABTest[];
  }

  /**
   * Subscribe to test results
   */
  subscribe(listener: (testId: string, results: ABTestResults) => void): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  // Private helper methods
  private generateTestId(): string {
    return `test_${Date.now()}_${Math.random().toString(36).substring(2, 11)}`;
  }

  private generateVariantId(): string {
    return `variant_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`;
  }

  private updateConversionRate(variant: TestVariant): void {
    variant.conversionRate = variant.impressions > 0
      ? variant.conversions / variant.impressions
      : 0;
  }

  private checkStatisticalSignificance(testId: string): void {
    const test = this.tests.get(testId);
    if (!test) return;

    // Check if we have enough data
    const totalImpressions = test.variants.reduce((sum, v) => sum + v.impressions, 0);
    if (totalImpressions >= test.minimumSampleSize) {
      this.analyzeTest(testId);
    }
  }

  private calculatePValue(control: TestVariant, variant: TestVariant): number {
    // Two-proportion z-test
    const p1 = control.conversionRate;
    const p2 = variant.conversionRate;
    const n1 = control.impressions;
    const n2 = variant.impressions;

    if (n1 === 0 || n2 === 0) return 1;

    const pooledP = (control.conversions + variant.conversions) / (n1 + n2);
    const se = Math.sqrt(pooledP * (1 - pooledP) * (1 / n1 + 1 / n2));

    if (se === 0) return 1;

    const z = Math.abs(p1 - p2) / se;
    return 2 * (1 - this.standardNormalCDF(z));
  }

  private calculateConfidenceInterval(variant: TestVariant): [number, number] {
    const p = variant.conversionRate;
    const n = variant.impressions;

    if (n === 0) return [0, 0];

    const z = 1.96; // 95% confidence
    const se = Math.sqrt((p * (1 - p)) / n);

    const lower = Math.max(0, p - z * se);
    const upper = Math.min(1, p + z * se);

    return [parseFloat(lower.toFixed(4)), parseFloat(upper.toFixed(4))];
  }

  private calculateStatisticalPower(test: ABTest): number {
    // Simplified power calculation
    if (test.variants.length < 2) return 0;

    const control = test.variants[0];
    const variant = test.variants[1];

    const effectSize = Math.abs(variant.conversionRate - control.conversionRate);
    const pooledSD = Math.sqrt(
      (control.conversionRate * (1 - control.conversionRate) / control.impressions) +
      (variant.conversionRate * (1 - variant.conversionRate) / variant.impressions)
    );

    if (pooledSD === 0) return 0;

    const zAlpha = 1.96; // 95% confidence
    const zBeta = (effectSize / pooledSD) - zAlpha;

    return this.standardNormalCDF(zBeta);
  }

  private standardNormalCDF(x: number): number {
    // Approximation of standard normal CDF
    const a1 = 0.254829592;
    const a2 = -0.284496736;
    const a3 = 1.421413741;
    const a4 = -1.453152027;
    const a5 = 1.061405429;
    const p = 0.3275911;

    const sign = x < 0 ? -1 : 1;
    x = Math.abs(x) / Math.sqrt(2.0);

    const t = 1.0 / (1.0 + p * x);
    const y = 1.0 - (((((a5 * t + a4) * t) + a3) * t + a2) * t + a1) * t * Math.exp(-x * x);

    return 0.5 * (1.0 + sign * y);
  }

  private generateRecommendations(test: ABTest, bestVariant: TestVariant, isSignificant: boolean): string[] {
    const recommendations: string[] = [];

    if (isSignificant) {
      recommendations.push(`Variant "${bestVariant.name}" is statistically better than control`);
      recommendations.push(`Apply this variant to 100% of traffic for maximum impact`);
    } else {
      recommendations.push(`No statistically significant difference found yet`);
      if (test.variants.some(v => v.impressions < test.minimumSampleSize / test.variants.length)) {
        recommendations.push(`Continue running test to collect more data`);
      } else {
        recommendations.push(`Consider ending test or creating new variants`);
      }
    }

    // Performance insights
    const avgRate = test.variants.reduce((sum, v) => sum + v.conversionRate, 0) / test.variants.length;
    if (bestVariant.conversionRate > avgRate * 1.1) {
      recommendations.push(`Outstanding performance - exceeds average by ${((bestVariant.conversionRate / avgRate - 1) * 100).toFixed(1)}%`);
    }

    return recommendations;
  }

  private setupAutoAnalysis(): void {
    if (typeof window === 'undefined') return;
    // Auto-analyze active tests every 5 minutes
    setInterval(() => {
      this.activeTests.forEach(testId => {
        this.checkStatisticalSignificance(testId);
      });
    }, 5 * 60 * 1000);
  }

  private loadTestsFromStorage(): void {
    if (typeof window === 'undefined') return;
    try {
      const saved = localStorage.getItem('ab_tests');
      if (saved) {
        const parsed = JSON.parse(saved) as Record<string, ABTest>;
        Object.entries(parsed).forEach(([id, test]) => {
          this.tests.set(id, test);
          if (test.status === 'running') {
            this.activeTests.add(id);
          }
        });
      }
    } catch (error) {
      console.warn('Failed to load A/B tests from storage:', error);
    }
  }

  private saveTestsToStorage(): void {
    if (typeof window === 'undefined') return;
    try {
      const data = Object.fromEntries(this.tests);
      localStorage.setItem('ab_tests', JSON.stringify(data));
    } catch (error) {
      console.warn('Failed to save A/B tests to storage:', error);
    }
  }

  private notifyTestStart(testId: string): void {
    // Could integrate with analytics or notification systems
    console.log(`A/B Test started: ${testId}`);
  }

  private notifyTestResults(testId: string, results: ABTestResults): void {
    this.listeners.forEach(listener => listener(testId, results));
  }
}

export const abTestingFramework = ABTestingFramework.getInstance();

// React hook for A/B testing
export function useABTest(testId: string): {
  test?: ABTest;
  isLoading: boolean;
  recordImpression: (variantId: string) => void;
  recordConversion: (variantId: string) => void;
} {
  const [test, setTest] = useState<ABTest | undefined>(() => abTestingFramework.getTest(testId));
  const [isLoading, setIsLoading] = useState(() => !abTestingFramework.getTest(testId));

  useEffect(() => {
    const currentTest = abTestingFramework.getTest(testId);

    // Only update if current state differs from what we found in framework
    // This prevents cascading renders if lazy init already set the correct value
    if (currentTest && test?.id !== currentTest.id) {
       // Moving to next tick to avoid "synchronous within effect" error
       const timeout = setTimeout(() => {
           setTest(currentTest);
           setIsLoading(false);
       }, 0);
       return () => clearTimeout(timeout);
    } else {
       // Moving to next tick to avoid "synchronous within effect" error
       const timeout = setTimeout(() => setIsLoading(false), 0);
       return () => clearTimeout(timeout);
    }

    const unsubscribe = abTestingFramework.subscribe((updatedTestId) => {
      if (updatedTestId === testId) {
        setTest(abTestingFramework.getTest(testId));
      }
    });

    return unsubscribe;
  }, [testId, test?.id]);

  const recordImpression = useCallback((variantId: string) => {
    abTestingFramework.recordImpression(testId, variantId);
  }, [testId]);

  const recordConversion = useCallback((variantId: string) => {
    abTestingFramework.recordConversion(testId, variantId);
  }, [testId]);

  return { test, isLoading, recordImpression, recordConversion };
}
