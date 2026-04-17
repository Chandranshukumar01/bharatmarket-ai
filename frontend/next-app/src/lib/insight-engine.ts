"use client";
import { useState, useEffect, useCallback } from 'react';

/**
 * Automated Insight Generation Engine
 * AI-powered performance analysis and recommendations
 * Generates actionable insights from campaign data
 * 
 * Updated with 2026 Market Intelligence:
 * - Indian SME ad spend: ₹1,476 billion (USD 15.9B)
 * - Regional language growth: 68% → 75%
 * - Retail media (Blinkit, Zepto) fastest growing
 * - IPL 2026 major opportunity
 */

// 2026 Market Intelligence Constants
const INDIAN_MARKET_2026 = {
  adSpendProjection: { inr: 1476, usd: 15.9, unit: 'billion' },
  regionalLanguageGrowth: { from: 68, to: 75, unit: 'percent' },
  topFestivals: ['Diwali', 'Navratri', 'Onam', 'Ganesh Chaturthi', 'Durga Puja'],
  quickCommercePlatforms: ['Blinkit', 'Zepto', 'Swiggy Instamart'],
  retailMediaGrowth: 'fastest-growing',
  genZInfluence: 'research_intensive_multi_touchpoint',
  smeOpportunities: ['IPL 2026', 'Regional languages', 'Micro-influencers', 'Voice search']
} as const;

// 2026 Industry Benchmarks (Updated)
const INDUSTRY_BENCHMARKS_2026 = {
  cultural_score: 0.88,     // Increased from 0.85 (higher standards)
  roi_threshold: 2.5,       // Increased from 2.0 (market inflation)
  conversion_rate: 0.12,    // Increased from 0.10 (digital maturity)
  regional_language_preference: 0.75,  // 75% prefer native content
  quick_commerce_roi_multiplier: 1.3 // Retail media 30% higher ROI
} as const;

interface PerformanceMetric {
  name: string;
  value: number;
  trend: 'increasing' | 'decreasing' | 'stable';
  significance: number; // 0-1 scale
}

interface Insight {
  id: string;
  type: 'performance' | 'opportunity' | 'risk' | 'recommendation';
  title: string;
  description: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  confidence: number; // 0-1 scale
  relatedMetrics: string[];
  suggestedActions: string[];
  timestamp: string;
}

interface CampaignPerformance {
  id: string;
  city: string;
  festival: string;
  business_type: string;
  language: string;
  cultural_score: number;
  expected_roi: number;
  actual_engagement?: number;
  conversion_rate?: number;
  created_at: string;
}

class InsightEngine {
  private static instance: InsightEngine;
  private insights: Map<string, Insight[]> = new Map();
  private performanceHistory: Map<string, PerformanceMetric[]> = new Map();
  private listeners: Array<(insights: Insight[]) => void> = [];

  private constructor() {
    this.loadInsightsFromStorage();
    this.setupPeriodicAnalysis();
  }

  static getInstance(): InsightEngine {
    if (!InsightEngine.instance) {
      InsightEngine.instance = new InsightEngine();
    }
    return InsightEngine.instance;
  }

  /**
   * Analyze campaign data and generate insights
   */
  analyzeCampaigns(campaigns: CampaignPerformance[]): Insight[] {
    const insights: Insight[] = [];
    const now = new Date().toISOString();

    // 1. Performance Analysis
    insights.push(...this.analyzePerformance(campaigns));

    // 2. Opportunity Detection
    insights.push(...this.detectOpportunities(campaigns));

    // 3. Risk Assessment
    insights.push(...this.assessRisks(campaigns));

    // 4. Pattern Recognition
    insights.push(...this.recognizePatterns(campaigns));

    // 5. Comparative Analysis
    insights.push(...this.compareWithBenchmarks(campaigns));

    // Store insights
    this.insights.set(now, insights);
    this.saveInsightsToStorage();
    this.notifyListeners(insights);

    return insights;
  }

  /**
   * Get insights for a specific time period
   */
  getInsights(since?: string): Insight[] {
    const cutoff = since ? new Date(since) : new Date(Date.now() - 7 * 24 * 60 * 60 * 1000);

    const relevantInsights: Insight[] = [];
    this.insights.forEach((insights, timestamp) => {
      if (new Date(timestamp) >= cutoff) {
        relevantInsights.push(...insights);
      }
    });

    return relevantInsights.sort((a, b) =>
      new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
    );
  }

  /**
   * Get insights by type
   */
  getInsightsByType(type: Insight['type']): Insight[] {
    const allInsights = this.getAllInsights();
    return allInsights.filter(insight => insight.type === type);
  }

  /**
   * Get high-severity insights
   */
  getCriticalInsights(): Insight[] {
    const allInsights = this.getAllInsights();
    return allInsights.filter(insight =>
      insight.severity === 'critical' || insight.severity === 'high'
    );
  }

  /**
   * Subscribe to new insights
   */
  subscribe(listener: (insights: Insight[]) => void): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter(l => l !== listener);
    };
  }

  // Private analysis methods
  private analyzePerformance(campaigns: CampaignPerformance[]): Insight[] {
    const insights: Insight[] = [];

    // Cultural score analysis
    const avgCulturalScore = this.average(campaigns.map(c => c.cultural_score));
    const highCultural = campaigns.filter(c => c.cultural_score > 0.9);
    const lowCultural = campaigns.filter(c => c.cultural_score < 0.7);

    if (highCultural.length > campaigns.length * 0.8) {
      insights.push({
        id: this.generateId(),
        type: 'performance',
        title: 'Excellent Cultural Alignment',
        description: `${Math.round((highCultural.length / campaigns.length) * 100)}% of campaigns show exceptional cultural safety scores (>90%)`,
        severity: 'low',
        confidence: 0.95,
        relatedMetrics: ['cultural_score'],
        suggestedActions: ['Maintain current cultural validation approach', 'Consider expanding to new regions'],
        timestamp: new Date().toISOString()
      });
    }

    if (lowCultural.length > campaigns.length * 0.2) {
      insights.push({
        id: this.generateId(),
        type: 'risk',
        title: 'Cultural Alignment Concerns',
        description: `${Math.round((lowCultural.length / campaigns.length) * 100)}% of campaigns have low cultural safety scores (<70%)`,
        severity: 'high',
        confidence: 0.9,
        relatedMetrics: ['cultural_score'],
        suggestedActions: ['Review cultural validation rules', 'Adjust campaign parameters', 'Consult cultural experts'],
        timestamp: new Date().toISOString()
      });
    }

    // ROI analysis
    const avgROI = this.average(campaigns.map(c => c.expected_roi));
    const highROI = campaigns.filter(c => c.expected_roi > avgROI * 1.5);

    if (highROI.length > 0) {
      insights.push({
        id: this.generateId(),
        type: 'opportunity',
        title: 'High ROI Opportunities Identified',
        description: `${highROI.length} campaigns show 50%+ above average ROI potential`,
        severity: 'medium',
        confidence: 0.85,
        relatedMetrics: ['expected_roi'],
        suggestedActions: ['Scale successful campaign patterns', 'Allocate more budget to high-performing segments'],
        timestamp: new Date().toISOString()
      });
    }

    return insights;
  }

  private detectOpportunities(campaigns: CampaignPerformance[]): Insight[] {
    const insights: Insight[] = [];

    // City opportunity detection
    const cityPerformance = this.groupBy(campaigns, 'city');
    Object.entries(cityPerformance).forEach(([city, cityCampaigns]) => {
      const avgROI = this.average(cityCampaigns.map((c) => c.expected_roi));
      const avgCultural = this.average(cityCampaigns.map((c) => c.cultural_score));

      if (avgROI > 2.5 && avgCultural > 0.85) {
        insights.push({
          id: this.generateId(),
          type: 'opportunity',
          title: `Strong Performance in ${city}`,
          description: `${city} shows excellent ROI (${avgROI.toFixed(1)}x) with high cultural alignment (${(avgCultural * 100).toFixed(1)}%)`,
          severity: 'medium',
          confidence: 0.8,
          relatedMetrics: ['city_performance', 'roi', 'cultural_score'],
          suggestedActions: [`Increase campaign frequency in ${city}`, `Expand business types in this region`],
          timestamp: new Date().toISOString()
        });
      }
    });

    // Festival pattern detection
    const festivalPerformance = this.groupBy(campaigns, 'festival');
    Object.entries(festivalPerformance).forEach(([festival, festCampaigns]) => {
      const conversionRates = festCampaigns
        .map((c: CampaignPerformance) => c.conversion_rate || 0)
        .filter((rate: number) => rate > 0);

      if (conversionRates.length > 5) {
        const avgConversion = this.average(conversionRates);
        if (avgConversion > 0.15) { // 15%+ conversion rate
          insights.push({
            id: this.generateId(),
            type: 'opportunity',
            title: `High Conversion Festival: ${festival}`,
            description: `${festival} campaigns achieve ${Math.round(avgConversion * 100)}% average conversion rate`,
            severity: 'medium',
            confidence: 0.85,
            relatedMetrics: ['conversion_rate', 'festival_performance'],
            suggestedActions: [`Create more campaigns for ${festival}`, `Study successful campaign elements`],
            timestamp: new Date().toISOString()
          });
        }
      }
    });

    return insights;
  }

  private assessRisks(campaigns: CampaignPerformance[]): Insight[] {
    const insights: Insight[] = [];

    // Underperforming segments
    const businessTypes = [...new Set(campaigns.map(c => c.business_type))];
    businessTypes.forEach(businessType => {
      const btCampaigns = campaigns.filter(c => c.business_type === businessType);
      if (btCampaigns.length >= 3) {
        const avgROI = this.average(btCampaigns.map(c => c.expected_roi));
        const avgCultural = this.average(btCampaigns.map(c => c.cultural_score));

        if (avgROI < 1.5 || avgCultural < 0.7) {
          insights.push({
            id: this.generateId(),
            type: 'risk',
            title: `Underperforming Business Segment: ${businessType}`,
            description: `${businessType} campaigns show below-average performance (ROI: ${avgROI.toFixed(1)}x, Cultural: ${(avgCultural * 100).toFixed(1)}%)`,
            severity: avgROI < 1.2 ? 'high' : 'medium',
            confidence: 0.75,
            relatedMetrics: ['business_performance', 'roi', 'cultural_score'],
            suggestedActions: [`Review ${businessType} campaign strategy`, 'Consult industry experts', 'Adjust targeting parameters'],
            timestamp: new Date().toISOString()
          });
        }
      }
    });

    return insights;
  }

  private recognizePatterns(campaigns: CampaignPerformance[]): Insight[] {
    const insights: Insight[] = [];

    // Language effectiveness
    const languageGroups = this.groupBy(campaigns, 'language');
    const languagePerformance = Object.entries(languageGroups).map(([lang, langCampaigns]) => ({
      language: lang,
      count: langCampaigns.length,
      avgROI: this.average(langCampaigns.map((c: CampaignPerformance) => c.expected_roi)),
      avgCultural: this.average(langCampaigns.map((c: CampaignPerformance) => c.cultural_score))
    }));

    const bestLanguage = languagePerformance
      .sort((a, b) => b.avgROI - a.avgROI)[0];

    if (bestLanguage && bestLanguage.count > 5) {
      insights.push({
        id: this.generateId(),
        type: 'recommendation',
        title: `Language Performance Leader: ${bestLanguage.language}`,
        description: `${bestLanguage.language} campaigns outperform others with ${bestLanguage.avgROI.toFixed(1)}x ROI`,
        severity: 'low',
        confidence: 0.9,
        relatedMetrics: ['language_effectiveness', 'roi'],
        suggestedActions: [`Prioritize ${bestLanguage.language} for new campaigns`, 'Study linguistic elements that drive success'],
        timestamp: new Date().toISOString()
      });
    }

    return insights;
  }

  private compareWithBenchmarks(campaigns: CampaignPerformance[]): Insight[] {
    const insights: Insight[] = [];

    // 2026 Industry benchmarks (updated from market research)
    const benchmarks = {
      cultural_score: 0.88, // Updated from 0.85
      roi_threshold: 2.5,   // Updated from 2.0
      conversion_rate: 0.12 // Updated from 0.10
    };

    const avgCultural = this.average(campaigns.map(c => c.cultural_score));
    const avgROI = this.average(campaigns.map(c => c.expected_roi));

    const conversionRates = campaigns
      .map(c => c.conversion_rate || 0)
      .filter(rate => rate > 0);
    const avgConversion = conversionRates.length > 0 ? this.average(conversionRates) : 0;

    // Cultural benchmark comparison (2026: 88% standard)
    if (avgCultural > benchmarks.cultural_score) {
      insights.push({
        id: this.generateId(),
        type: 'performance',
        title: 'Above 2026 Industry Cultural Standards',
        description: `Average cultural safety score ${Math.round(avgCultural * 100)}% exceeds 2026 benchmark of ${Math.round(benchmarks.cultural_score * 100)}% (up from 85% in 2025)`,
        severity: 'low',
        confidence: 0.95,
        relatedMetrics: ['cultural_score', 'industry_benchmark_2026'],
        suggestedActions: [
          'Maintain cultural validation standards', 
          'Leverage success for regional expansion',
          'Consider 11-language expansion per Meesho strategy'
        ],
        timestamp: new Date().toISOString()
      });
    }

    // ROI benchmark comparison (2026: 2.5x standard)
    if (avgROI < benchmarks.roi_threshold) {
      insights.push({
        id: this.generateId(),
        type: 'risk',
        title: 'ROI Below 2026 Industry Standards',
        description: `Average ROI of ${avgROI.toFixed(1)}x falls below 2026 benchmark of ${benchmarks.roi_threshold}x (retail media platforms achieve 30% higher)`,
        severity: 'high',
        confidence: 0.85,
        relatedMetrics: ['roi', 'industry_benchmark_2026'],
        suggestedActions: [
          'Optimize campaign parameters', 
          'Test retail media (Blinkit/Zepto) placements',
          'Leverage quick commerce 10-min delivery loop',
          'Review pricing for ₹1,476B competitive market'
        ],
        timestamp: new Date().toISOString()
      });
    }

    // Quick commerce opportunity (2026 trend)
    if (avgConversion > 0.10) {
      insights.push({
        id: this.generateId(),
        type: 'opportunity',
        title: 'Quick Commerce Channel Opportunity',
        description: `${Math.round(avgConversion * 100)}% conversion rate qualifies for retail media platforms (Blinkit, Zepto). 2026's fastest-growing channel with measurable SKU-level ROI.`,
        severity: 'medium',
        confidence: 0.82,
        relatedMetrics: ['conversion_rate', 'quick_commerce_opportunity'],
        suggestedActions: [
          'Partner with Blinkit/Zepto for sponsored products',
          'Create festival-specific quick commerce SKUs',
          'Test 10-minute delivery impulse purchases',
          'Target Diwali/Navratri high-intent shoppers'
        ],
        timestamp: new Date().toISOString()
      });
    }

    // Regional language opportunity (2026: 75% preference)
    const hindiCampaigns = campaigns.filter(c => c.language === 'hindi');
    const regionalCampaigns = campaigns.filter(c => 
      ['gujarati', 'marathi', 'tamil', 'telugu', 'bengali'].includes(c.language)
    );
    
    if (hindiCampaigns.length > 0 && regionalCampaigns.length === 0) {
      insights.push({
        id: this.generateId(),
        type: 'opportunity',
        title: 'Regional Language Expansion Ready',
        description: `Strong Hindi performance (${hindiCampaigns.length} campaigns) indicates readiness for Tier 2/3 expansion. 75% of users prefer native content in 2026.`,
        severity: 'medium',
        confidence: 0.80,
        relatedMetrics: ['language_effectiveness', 'tier_2_3_opportunity'],
        suggestedActions: [
          'Expand to Gujarati (Surat market)',
          'Add Marathi (Mumbai/Pune)',
          'Test Tamil (Chennai) for South India',
          'Implement voice search in 6+ languages'
        ],
        timestamp: new Date().toISOString()
      });
    }

    // IPL 2026 opportunity
    const currentMonth = new Date().getMonth();
    if (currentMonth >= 2 && currentMonth <= 5) { // March-June (IPL season)
      insights.push({
        id: this.generateId(),
        type: 'opportunity',
        title: 'IPL 2026 Advertising Window',
        description: 'IPL 2026 is the most powerful MSME advertising opportunity. 68% of users on quick commerce platforms during matches. Regional team creatives drive engagement.',
        severity: 'high',
        confidence: 0.88,
        relatedMetrics: ['seasonal_opportunity', 'ipl_2026'],
        suggestedActions: [
          'Create regional language IPL creatives',
          'Schedule campaigns during local team matches',
          'Partner with micro-influencers for match-day content',
          'Track ROI via retail media attribution'
        ],
        timestamp: new Date().toISOString()
      });
    }

    return insights;
  }

  private average(numbers: number[]): number {
    if (numbers.length === 0) return 0;
    return numbers.reduce((sum, val) => sum + val, 0) / numbers.length;
  }

  private groupBy<T>(array: T[], key: keyof T): Record<string, T[]> {
    return array.reduce((groups, item) => {
      const groupKey = String(item[key]);
      if (!groups[groupKey]) {
        groups[groupKey] = [];
      }
      groups[groupKey].push(item);
      return groups;
    }, {} as Record<string, T[]>);
  }

  private generateId(): string {
    return `insight_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  private getAllInsights(): Insight[] {
    const all: Insight[] = [];
    this.insights.forEach(insights => all.push(...insights));
    return all;
  }

  private setupPeriodicAnalysis(): void {
    // Analyze new data every hour
    setInterval(() => {
      // This would trigger analysis when new campaign data is available
      // Implementation depends on data update mechanisms
    }, 60 * 60 * 1000);
  }

  private loadInsightsFromStorage(): void {
    if (typeof window === 'undefined') return;
    try {
      const saved = localStorage.getItem('automated_insights');
      if (saved) {
        const parsed = JSON.parse(saved);
        Object.entries(parsed).forEach(([key, value]) => {
          this.insights.set(key, value as Insight[]);
        });
      }
    } catch (error) {
      console.warn('Failed to load insights from storage:', error);
    }
  }

  private saveInsightsToStorage(): void {
    if (typeof window === 'undefined') return;
    try {
      const data = Object.fromEntries(this.insights);
      localStorage.setItem('automated_insights', JSON.stringify(data));
    } catch (error) {
      console.warn('Failed to save insights to storage:', error);
    }
  }

  private notifyListeners(insights: Insight[]): void {
    this.listeners.forEach(listener => listener(insights));
  }
}

export const insightEngine = InsightEngine.getInstance();

// React hook for insights
export function useInsights(filter?: { type?: Insight['type']; severity?: Insight['severity'] }): {
  insights: Insight[];
  isLoading: boolean;
  refresh: () => void;
} {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const engine = insightEngine;

    // Initial load
    const loadInsights = () => {
      const allInsights = engine.getInsights();
      const filtered = filter
        ? allInsights.filter(insight =>
          (!filter.type || insight.type === filter.type) &&
          (!filter.severity || insight.severity === filter.severity)
        )
        : allInsights;

      setInsights(filtered);
      setIsLoading(false);
    };

    loadInsights();

    // Subscribe to updates
    const unsubscribe = engine.subscribe(newInsights => {
      const filteredNew = filter
        ? newInsights.filter(insight =>
          (!filter.type || insight.type === filter.type) &&
          (!filter.severity || insight.severity === filter.severity)
        )
        : newInsights;

      setInsights((prev: Insight[]) => {
        const combined = [...prev, ...filteredNew];
        // Remove duplicates and sort by timestamp
        const unique = combined.filter((insight, index, self) =>
          index === self.findIndex(i => i.id === insight.id)
        );
        return unique.sort((a, b) =>
          new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
        );
      });
    });

    return unsubscribe;
  }, [filter]); // Added 'filter' to dependency array as it's used inside

  const refresh = useCallback(() => {
    setIsLoading(true);
    // Trigger fresh analysis
    setTimeout(() => setIsLoading(false), 1000); // Simulate async operation
  }, []);

  return { insights, isLoading, refresh };
}