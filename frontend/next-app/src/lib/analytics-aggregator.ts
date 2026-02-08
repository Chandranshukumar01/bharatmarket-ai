/**
 * Client-side Analytics Aggregation Engine
 * Processes campaign data in browser to reduce server load
 * Optimized for Vercel free tier constraints
 */

interface CampaignData {
  id: string;
  city: string;
  festival: string;
  business_type: string;
  language: string;
  cultural_score: number;
  expected_roi: number;
  created_at: string;
}

interface AggregatedMetrics {
  totalCampaigns: number;
  avgCulturalScore: number;
  avgROI: number;
  cityDistribution: Record<string, number>;
  businessDistribution: Record<string, number>;
  culturalTrend: Array<{ date: string; score: number; count: number }>;
  dailyCounts: Array<{ date: string; count: number }>;
}

export class AnalyticsAggregator {
  private static instance: AnalyticsAggregator;
  private cache: Map<string, any> = new Map();
  private cacheTimeout = 5 * 60 * 1000; // 5 minutes

  private constructor() {}

  static getInstance(): AnalyticsAggregator {
    if (!AnalyticsAggregator.instance) {
      AnalyticsAggregator.instance = new AnalyticsAggregator();
    }
    return AnalyticsAggregator.instance;
  }

  /**
   * Process raw campaign data into aggregated metrics
   */
  aggregateCampaigns(campaigns: CampaignData[]): AggregatedMetrics {
    const cacheKey = `agg_${campaigns.length}_${this.hashCode(JSON.stringify(campaigns))}`;
    
    // Check cache first
    if (this.cache.has(cacheKey)) {
      const cached = this.cache.get(cacheKey);
      if (Date.now() - cached.timestamp < this.cacheTimeout) {
        return cached.data;
      }
    }

    // Process data
    const metrics: AggregatedMetrics = {
      totalCampaigns: campaigns.length,
      avgCulturalScore: 0,
      avgROI: 0,
      cityDistribution: {},
      businessDistribution: {},
      culturalTrend: [],
      dailyCounts: []
    };

    let totalCulturalScore = 0;
    let totalROI = 0;

    // Group by date for trend analysis
    const dateGroups: Record<string, { scores: number[]; count: number }> = {};

    campaigns.forEach(campaign => {
      // Basic aggregations
      totalCulturalScore += campaign.cultural_score;
      totalROI += campaign.expected_roi;

      // City distribution
      const city = campaign.city.toLowerCase();
      metrics.cityDistribution[city] = (metrics.cityDistribution[city] || 0) + 1;

      // Business distribution
      const business = campaign.business_type.toLowerCase();
      metrics.businessDistribution[business] = (metrics.businessDistribution[business] || 0) + 1;

      // Date grouping for trends
      const date = new Date(campaign.created_at).toISOString().split('T')[0];
      if (!dateGroups[date]) {
        dateGroups[date] = { scores: [], count: 0 };
      }
      dateGroups[date].scores.push(campaign.cultural_score);
      dateGroups[date].count++;
    });

    // Calculate averages
    metrics.avgCulturalScore = campaigns.length > 0 
      ? Math.round((totalCulturalScore / campaigns.length) * 1000) / 10 
      : 0;
    metrics.avgROI = campaigns.length > 0 
      ? Math.round((totalROI / campaigns.length) * 10) / 10 
      : 0;

    // Generate cultural trend data (last 7 days)
    const trendData = Object.entries(dateGroups)
      .sort(([a], [b]) => a.localeCompare(b))
      .slice(-7)
      .map(([date, data]) => ({
        date,
        score: Math.round((data.scores.reduce((a, b) => a + b, 0) / data.scores.length) * 1000) / 10,
        count: data.count
      }));

    metrics.culturalTrend = trendData;

    // Generate daily counts
    metrics.dailyCounts = Object.entries(dateGroups)
      .sort(([a], [b]) => a.localeCompare(b))
      .slice(-7)
      .map(([date, data]) => ({
        date,
        count: data.count,
        name: `Day ${Object.keys(dateGroups).indexOf(date) + 1}`
      }));

    // Cache results
    this.cache.set(cacheKey, {
      data: metrics,
      timestamp: Date.now()
    });

    return metrics;
  }

  /**
   * Smart sampling for large datasets
   */
  sampleData<T>(data: T[], sampleRate: number = 0.1): T[] {
    if (data.length <= 100) return data; // Don't sample small datasets
    
    const sampleSize = Math.max(50, Math.floor(data.length * sampleRate));
    const sampled: T[] = [];
    const step = data.length / sampleSize;
    
    for (let i = 0; i < sampleSize; i++) {
      const index = Math.floor(i * step);
      sampled.push(data[Math.min(index, data.length - 1)]);
    }
    
    return sampled;
  }

  /**
   * Calculate statistical significance for A/B tests
   */
  calculateSignificance(control: number[], variant: number[]): {
    pValue: number;
    significant: boolean;
    confidence: string;
  } {
    // Simplified t-test implementation for client-side
    const controlMean = this.mean(control);
    const variantMean = this.mean(variant);
    const controlVar = this.variance(control, controlMean);
    const variantVar = this.variance(variant, variantMean);
    
    const pooledStdErr = Math.sqrt(
      (controlVar / control.length) + (variantVar / variant.length)
    );
    
    const tStat = Math.abs(variantMean - controlMean) / pooledStdErr;
    const pValue = this.tTestPValue(tStat, control.length + variant.length - 2);
    
    return {
      pValue: Math.round(pValue * 10000) / 10000,
      significant: pValue < 0.05,
      confidence: pValue < 0.05 ? "95%" : pValue < 0.1 ? "90%" : "<90%"
    };
  }

  /**
   * Detect anomalies in campaign performance
   */
  detectAnomalies(data: number[], threshold: number = 2): number[] {
    const mean = this.mean(data);
    const stdDev = Math.sqrt(this.variance(data, mean));
    return data
      .map((value, index) => Math.abs(value - mean) > threshold * stdDev ? index : -1)
      .filter(index => index !== -1);
  }

  // Helper methods
  private mean(values: number[]): number {
    return values.reduce((a, b) => a + b, 0) / values.length;
  }

  private variance(values: number[], mean: number): number {
    return values.reduce((acc, val) => acc + Math.pow(val - mean, 2), 0) / (values.length - 1);
  }

  private tTestPValue(t: number, df: number): number {
    // Simplified approximation
    return 2 * (1 - this.normalCDF(Math.abs(t)));
  }

  private normalCDF(x: number): number {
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

  private hashCode(str: string): number {
    let hash = 0;
    for (let i = 0; i < str.length; i++) {
      const char = str.charCodeAt(i);
      hash = ((hash << 5) - hash) + char;
      hash = hash & hash; // Convert to 32-bit integer
    }
    return Math.abs(hash);
  }

  /**
   * Clear cache to free memory
   */
  clearCache(): void {
    this.cache.clear();
  }

  /**
   * Get cache statistics
   */
  getCacheStats(): { size: number; hitRate: number } {
    return {
      size: this.cache.size,
      hitRate: 0 // Would need to track hits/misses for real stats
    };
  }
}

// Export singleton instance
export const analyticsAggregator = AnalyticsAggregator.getInstance();