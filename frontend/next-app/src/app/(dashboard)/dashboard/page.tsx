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
        <div className="p-8">
            <div className="flex justify-between items-center mb-8">
                <div>
                    <h2 className="text-3xl font-bold">Dashboard Overview</h2>
                    <p className="text-muted-foreground">Professional campaign analytics and insights</p>
                </div>
                <div className="flex gap-4">
                    <input
                        type="search"
                        placeholder="Filter campaigns..."
                        className="px-3 py-2 border rounded-md text-sm w-64"
                        value={searchTerm}
                        onChange={(e) => setSearchTerm(e.target.value)}
                    />
                    <Button variant="outline" onClick={handleShare} className="flex items-center gap-2">
                        <Share2 className="h-4 w-4" />
                        Share View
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

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 space-y-6">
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
                <div className="space-y-6">
<<<<<<< HEAD
                    <FreeTierStatus />

                    <PerformanceInsights insights={insights} loading={insightsLoading} />
=======
                    <Card>
                        <CardHeader>
                            <div className="flex items-center gap-2">
                                <Lightbulb className="h-5 w-5 text-yellow-500" />
                                <CardTitle>Performance Insights</CardTitle>
                            </div>
                            <CardDescription>AI-generated growth recommendations</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            {insightsLoading ? (
                                <div className="flex justify-center py-8">
                                    <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                                </div>
                            ) : insights.length > 0 ? (
                                insights.slice(0, 4).map((insight, idx) => (
                                        <div key={idx} className={`p-4 rounded-lg border-l-4 ${insight.severity === 'high' ? 'bg-destructive/10 border-destructive' :
                                            insight.severity === 'medium' ? 'bg-amber-500/10 border-amber-500' :
                                                'bg-blue-500/10 border-blue-500'
                                        }`}>
                                        <h4 className="font-semibold text-sm">{insight.title}</h4>
                                        <p className="text-xs text-muted-foreground mt-1">{insight.description}</p>
                                    </div>
                                ))
                            ) : (
                                <div className="text-center py-8 text-sm text-muted-foreground">
                                    Continue generating campaigns to unlock deeper insights.
                                </div>
                            )}
                        </CardContent>
                    </Card>
>>>>>>> origin/main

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

