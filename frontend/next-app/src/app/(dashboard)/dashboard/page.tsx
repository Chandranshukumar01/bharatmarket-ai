"use client";

import { useEffect, useState, useMemo } from "react";
import dynamic from "next/dynamic";
import { useAuth } from "@clerk/nextjs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "src/components/ui/card";
import {
    Loader2,
    Share2
} from "lucide-react";
import { analyticsAggregator } from "src/lib/analytics-aggregator";
import { useInsights } from "src/lib/insight-engine";
import { useDashboardView } from "src/lib/dashboard-view-manager";
import { Button } from "src/components/ui/button";
import { Input } from "src/components/ui/input";
import { FreeTierStatus } from "src/components/layout/free-tier-status";
import { StatsCards } from "src/components/analytics/stats-cards";
import { RecentCampaignsTable } from "src/components/analytics/recent-campaigns-table";
import { PerformanceInsights } from "src/components/analytics/performance-insights";

// Lazy load heavy charts
const PerformanceCharts = dynamic(() => import("src/components/analytics/performance-charts").then(mod => mod.PerformanceCharts), {
    ssr: false,
    loading: () => <div className="h-[400px] w-full bg-muted animate-pulse rounded-xl" />
});

export default function DashboardPage() {
    const { getToken, isLoaded, isSignedIn } = useAuth();
    const [recentCampaigns, setRecentCampaigns] = useState<any[]>([]);
    const [chartData, setChartData] = useState<any>({ city_distribution: [], business_roi: [] });
    const [loading, setLoading] = useState(true);
    const { insights, isLoading: insightsLoading } = useInsights();
    const { state, setFilter } = useDashboardView();
    const [searchTerm, setSearchTerm] = useState("");
    const [filteredStats, setFilteredStats] = useState<any>(null); // To store stats after filtering

    useEffect(() => {
        const fetchData = async () => {
            if (!isLoaded || !isSignedIn) return;

            try {
                const token = await getToken();
                const headers = { Authorization: `Bearer ${token}` };

                // 1. Fetch Recent Records
                const historyRes = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/history/campaigns?limit=50`, { headers });
                if (historyRes.ok) {
                    const data = await historyRes.json();
                    const campaigns = data.items || [];
                    setRecentCampaigns(campaigns);

                    // Initialize Filtering Engine
                    // Dynamically import to avoid server-side issues if any
                    import("src/lib/filtering-engine").then(({ filteringEngine, prepareCampaignsForIndexing }) => {
                        const indexed = prepareCampaignsForIndexing(campaigns);
                        filteringEngine.indexCampaigns(indexed);
                    });
                }

                // 2. Fetch Chart Data
                const chartsRes = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/analytics/metrics/charts`, { headers });
                if (chartsRes.ok) {
                    const data = await chartsRes.json();
                    setChartData(data);
                }

            } catch (error) {
                console.error("Failed to fetch dashboard data:", error);
            } finally {
                setLoading(false);
            }
        };

        fetchData();
    }, [isLoaded, isSignedIn, getToken]);

    // Handle Search/Filtering
    useEffect(() => {
        if (!searchTerm) {
            setFilteredStats(null);
            return;
        }

        import("src/lib/filtering-engine").then(({ filteringEngine, prepareCampaignsForIndexing }) => {
            // Re-index to be safe (or could maintain state)
            const indexed = prepareCampaignsForIndexing(recentCampaigns);
            filteringEngine.indexCampaigns(indexed);

            const filtered = filteringEngine.filterCampaigns(indexed, { searchTerm });
            // Update stats based on filtered data (simplified for this demo)
            // In a real app, you'd re-aggregate based on 'filtered'
            // For now, we'll just log or could update a 'displayCampaigns' state
            console.log("Filtered campaigns:", filtered.length);
        });
    }, [searchTerm, recentCampaigns]);


    // Use AnalyticsAggregator for client-side processing
    const aggregatedData = useMemo(() => {
        if (recentCampaigns.length === 0) return null;
        // Sample data for performance if needed
        const sampled = analyticsAggregator.sampleData(recentCampaigns);
        return analyticsAggregator.aggregateCampaigns(sampled);
    }, [recentCampaigns]);

    const computedStats = useMemo(() => {
        if (!aggregatedData) {
            return {
                totalCampaigns: 0,
                uniqueCitiesCount: 0,
                avgRoi: "0.0",
                cityDistribution: [],
                businessRoi: []
            };
        }

        return {
            totalCampaigns: aggregatedData.totalCampaigns,
            uniqueCitiesCount: Object.keys(aggregatedData.cityDistribution).length,
            avgRoi: aggregatedData.avgROI.toFixed(1),
            cityDistribution: Object.entries(aggregatedData.cityDistribution).map(([name, value]) => ({
                name: name.replace(/^\w/, c => c.toUpperCase()),
                value
            })),
            businessRoi: Object.entries(aggregatedData.businessDistribution).map(([name, count]) => ({
                name: name.replace(/^\w/, c => c.toUpperCase()),
                roi: chartData.business_roi?.find((b: any) => b.name.toLowerCase() === name.toLowerCase())?.roi || 0
            }))
        };
    }, [aggregatedData, chartData.business_roi]);

    const handleShare = () => {
        const url = window.location.href;
        navigator.clipboard.writeText(url);
        alert("Dashboard view link copied to clipboard!");
    };

    if (loading) {
        return (
            <div className="flex h-screen items-center justify-center">
                <Loader2 className="h-8 w-8 animate-spin text-primary" />
            </div>
        );
    }

    return (
        <div className="p-4 md:p-6 lg:p-8">
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-6 md:mb-8">
                <div>
                    <h2 className="text-2xl md:text-3xl font-bold">Dashboard Overview</h2>
                    <p className="text-sm md:text-base text-muted-foreground">Professional campaign analytics and insights</p>
                </div>
                <div className="flex gap-2 md:gap-4 w-full sm:w-auto">
                    <input
                        type="search"
                        placeholder="Filter campaigns..."
                        className="px-3 py-2 border rounded-md text-sm flex-1 sm:w-64"
                        value={searchTerm}
                        onChange={(e) => setSearchTerm(e.target.value)}
                    />
                    <Button variant="outline" onClick={handleShare} className="flex items-center gap-2 shrink-0">
                        <Share2 className="h-4 w-4" />
                        <span className="hidden sm:inline">Share View</span>
                    </Button>
                </div>
            </div>

            {/* Stats Cards */}
            <StatsCards stats={{
                totalCampaigns: computedStats.totalCampaigns,
                uniqueCitiesCount: computedStats.uniqueCitiesCount,
                avgRoi: computedStats.avgRoi,
                avgCulturalScore: aggregatedData?.avgCulturalScore || 0
            }} />

            <div className="grid grid-cols-1 xl:grid-cols-3 gap-4 md:gap-6">
                <div className="xl:col-span-2 space-y-4 md:space-y-6">
                    {/* 1. Performance Charts */}
                    <PerformanceCharts
                        cityData={computedStats.cityDistribution}
                        businessData={computedStats.businessRoi}
                        culturalTrendData={aggregatedData?.culturalTrend || []}
                        dailyCounts={aggregatedData?.dailyCounts || []}
                    />

                    {/* 2. Recent Records */}
                    <RecentCampaignsTable campaigns={recentCampaigns} />
                </div>

                {/* 3. Automated Insights & Infrastructure Section */}
                <div className="space-y-4 md:space-y-6">
                    <FreeTierStatus />

                    <PerformanceInsights insights={insights} loading={insightsLoading} />

                    <Card>
                        <CardHeader>
                            <CardTitle>Collaborative Presets</CardTitle>
                            <CardDescription>Saved dashboard views</CardDescription>
                        </CardHeader>
                        <CardContent>
                            <div className="text-xs text-muted-foreground">
                                No presets saved yet. Adjust your filters and save the current view for your team.
                            </div>
                        </CardContent>
                    </Card>
                </div>
            </div>
        </div>
    );
}

