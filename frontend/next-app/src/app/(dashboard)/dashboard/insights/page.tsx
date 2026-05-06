"use client";

import { useEffect, useState, useCallback } from "react";
import { useAuth } from "@clerk/nextjs";
import { Loader2 } from "lucide-react";
import { PerformanceCharts } from "../../../../components/analytics/performance-charts";
import { RevenueAttribution } from "../../../../components/analytics/revenue-attribution";

import { useApiClient, API_ENDPOINTS } from "src/lib/api-client";

interface ChartDataItem {
    name: string;
    value: number;
}

interface BusinessRoiItem {
    name: string;
    roi: number;
}

interface TrendItem {
    date: string;
    score: number;
    count: number;
}

interface DailyCountItem {
    date: string;
    count: number;
}

interface ChartData {
    city_distribution: ChartDataItem[];
    business_roi: BusinessRoiItem[];
    cultural_safety_trend: TrendItem[];
    daily_campaign_counts: DailyCountItem[];
}

interface CampaignItem {
    city: string;
    business_type: string;
    expected_roi: string | number;
    cultural_score: number;
    created_at: string;
}

export default function AnalyticsPage() {
    const { isLoaded, isSignedIn } = useAuth();
    const [chartData, setChartData] = useState<ChartData>({
        city_distribution: [],
        business_roi: [],
        cultural_safety_trend: [],
        daily_campaign_counts: []
    });
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [lastUpdated, setLastUpdated] = useState<Date>(new Date());
    const api = useApiClient();

    const fetchData = useCallback(async () => {
        if (!isLoaded || !isSignedIn) {
            setLoading(false);
            return;
        }

        try {
            setError(null);

            // Fetch Chart Data from metrics API
            const data = await api.get<ChartData>(API_ENDPOINTS.analytics.charts);
            if (data) {
                setChartData(data);
            }

            // Fetch specific trend data if needed
            try {
                const trendData = await api.get<TrendItem[]>(API_ENDPOINTS.analytics.culturalTrend + "?days=7");
                if (trendData) {
                    setChartData((prev: ChartData) => ({
                        ...prev,
                        cultural_safety_trend: trendData
                    }));
                }
            } catch (err) {
                console.warn("Trend data fetch failed, using fallback from main charts", err);
            }

            // Also fetch history to compute stats if charts API returns empty
            const historyData = await api.get<{ items: CampaignItem[] }>(API_ENDPOINTS.history.campaigns + "?limit=50");
            const items = historyData?.items || [];

            // Build fallback data from history if charts API is empty
            if ((!chartData.city_distribution || chartData.city_distribution.length === 0) && items.length > 0) {
                const cityCounts: Record<string, number> = {};
                const businessRoi: Record<string, { sum: number; count: number }> = {};

                items.forEach((item: CampaignItem) => {
                    // City distribution
                    const city = (item.city || "").toLowerCase();
                    if (city) {
                        cityCounts[city] = (cityCounts[city] || 0) + 1;
                    }

                    // Business ROI
                    const bizType = (item.business_type || "").toLowerCase();
                    const roi = typeof item.expected_roi === 'string' ? parseFloat(item.expected_roi) : item.expected_roi || 0;
                    if (bizType) {
                        if (!businessRoi[bizType]) {
                            businessRoi[bizType] = { sum: 0, count: 0 };
                        }
                        businessRoi[bizType].sum += roi;
                        businessRoi[bizType].count += 1;
                    }
                });

                const cityDistribution = Object.entries(cityCounts).map(([name, value]) => ({
                    name: name.charAt(0).toUpperCase() + name.slice(1),
                    value,
                }));

                const businessData = Object.entries(businessRoi).map(([name, d]) => ({
                    name: name.charAt(0).toUpperCase() + name.slice(1),
                    roi: d.count > 0 ? parseFloat((d.sum / d.count).toFixed(1)) : 0,
                }));

                setChartData(prev => ({
                    ...prev,
                    city_distribution: cityDistribution,
                    business_roi: businessData,
                }));
            }

            setLastUpdated(new Date());
        } catch (err) {
            console.error("Failed to fetch analytics data:", err);
            setError(err instanceof Error ? err.message : "Failed to load analytics data. Please try again.");
        } finally {
            setLoading(false);
        }
    }, [isLoaded, isSignedIn, api, chartData.city_distribution]);

    // Auto-refresh every 30 seconds
    useEffect(() => {
        const interval = setInterval(() => {
            fetchData();
        }, 30000);

        return () => clearInterval(interval);
    }, [fetchData]);

    useEffect(() => {
        fetchData();
    }, [fetchData]);

    if (loading) {
        return (
            <div className="flex h-screen items-center justify-center">
                <Loader2 className="h-8 w-8 animate-spin text-primary" />
            </div>
        );
    }

    return (
        <div className="p-8">
            <div className="mb-8 flex justify-between items-start">
                <div>
                    <h2 className="text-3xl font-bold">System Analytics</h2>
                    <p className="text-muted-foreground mt-1">
                        Monitor campaign performance, cultural alignment, and ROI projections.
                    </p>
                </div>
                <div className="text-right text-sm text-muted-foreground">
                    <div>Last updated: {lastUpdated.toLocaleTimeString()}</div>
                    <button
                        onClick={() => {
                            setLoading(true);
                            fetchData();
                        }}
                        className="mt-1 text-primary hover:underline"
                    >
                        Refresh now
                    </button>
                </div>
            </div>
            <PerformanceCharts
                cityData={chartData.city_distribution || []}
                businessData={chartData.business_roi || []}
                culturalTrendData={chartData.cultural_safety_trend || []}
                dailyCounts={chartData.daily_campaign_counts || []}
                loading={loading}
                error={error}
            />

            <div className="mt-8">
                <RevenueAttribution customerId="demo_sme_customer" />
            </div>
        </div>
    );
}
