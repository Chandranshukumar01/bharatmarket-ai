"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { Loader2 } from "lucide-react";
import { PerformanceCharts } from "../../../../components/analytics/performance-charts";
import { RevenueAttribution } from "../../../../components/analytics/revenue-attribution";

export default function AnalyticsPage() {
    const { getToken, isLoaded, isSignedIn } = useAuth();
    const [chartData, setChartData] = useState<any>({
        city_distribution: [],
        business_roi: [],
        cultural_safety_trend: [],
        daily_campaign_counts: []
    });
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [lastUpdated, setLastUpdated] = useState<Date>(new Date());

    const fetchData = async () => {
        if (!isLoaded || !isSignedIn) {
            setLoading(false);
            return;
        }

        try {
            setError(null);
            const token = await getToken();
            const headers = { Authorization: `Bearer ${token}` };

            // Fetch Chart Data from metrics API
            const chartsRes = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/analytics/metrics/charts`, { headers });
            if (chartsRes.ok) {
                const data = await chartsRes.json();
                setChartData(data);
            } else {
                throw new Error(`API returned status ${chartsRes.status}`);
            }

            // Fetch specific trend data if needed
            const trendRes = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/analytics/metrics/cultural-trend?days=7`, { headers });
            if (trendRes.ok) {
                const trendData = await trendRes.json();
                setChartData((prev: any) => ({
                    ...prev,
                    cultural_safety_trend: trendData
                }));
            }

            // Also fetch history to compute stats if charts API returns empty
            const historyRes = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/history/campaigns?limit=50`, { headers });
            if (historyRes.ok) {
                const historyData = await historyRes.json();
                const items = historyData.items || [];

                // Build fallback data from history if charts API is empty
                if ((!chartData.city_distribution || chartData.city_distribution.length === 0) && items.length > 0) {
                    const cityCounts: Record<string, number> = {};
                    const businessRoi: Record<string, { sum: number; count: number }> = {};

                    items.forEach((item: any) => {
                        // City distribution
                        const city = (item.city || "").toLowerCase();
                        if (city) {
                            cityCounts[city] = (cityCounts[city] || 0) + 1;
                        }

                        // Business ROI
                        const bizType = (item.business_type || "").toLowerCase();
                        const roi = parseFloat(item.expected_roi) || 0;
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

                    const businessData = Object.entries(businessRoi).map(([name, data]) => ({
                        name: name.charAt(0).toUpperCase() + name.slice(1),
                        roi: data.count > 0 ? parseFloat((data.sum / data.count).toFixed(1)) : 0,
                    }));

                    setChartData({
                        city_distribution: cityDistribution,
                        business_roi: businessData,
                    });
                }
            }

            setLastUpdated(new Date());
        } catch (error) {
            console.error("Failed to fetch analytics data:", error);
            setError(error instanceof Error ? error.message : "Unknown error occurred");
        } finally {
            setLoading(false);
        }
    };

    // Auto-refresh every 30 seconds
    useEffect(() => {
        const interval = setInterval(() => {
            fetchData();
        }, 30000);

        return () => clearInterval(interval);
    }, []);

    useEffect(() => {
        fetchData();
    }, [isLoaded, isSignedIn, getToken]);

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