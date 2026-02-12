"use client";

import { useEffect, useState, useMemo } from "react";
import { useAuth } from "@clerk/nextjs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "src/components/ui/card";
import {
    BarChart3,
    History as HistoryIcon,
    MapPin,
    TrendingUp,
    Loader2,
    Lightbulb,
    Share2
} from "lucide-react";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "src/components/ui/table";
import { PerformanceCharts } from "src/components/analytics/performance-charts";
import { analyticsAggregator } from "src/lib/analytics-aggregator";
import { useInsights } from "src/lib/insight-engine";
import { useDashboardView } from "src/lib/dashboard-view-manager";
import { Button } from "src/components/ui/button";
import { FreeTierStatus } from "src/components/layout/free-tier-status";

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
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Total Campaigns</CardTitle>
                        <HistoryIcon className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{computedStats.totalCampaigns}</div>
                        <p className="text-xs text-muted-foreground">Aggregated across all cities</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Active Cities</CardTitle>
                        <MapPin className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{computedStats.uniqueCitiesCount}</div>
                        <p className="text-xs text-muted-foreground">Strategic regional coverage</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Avg. ROI</CardTitle>
                        <TrendingUp className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{computedStats.avgRoi}x</div>
                        <p className="text-xs text-muted-foreground">Performance score</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Safety Score</CardTitle>
                        <BarChart3 className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{aggregatedData?.avgCulturalScore || 0}%</div>
                        <p className="text-xs text-muted-foreground">Cultural alignment avg</p>
                    </CardContent>
                </Card>
            </div>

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
                    <Card>
                        <CardHeader>
                            <CardTitle>Recent Campaigns</CardTitle>
                            <CardDescription>Latest generated marketing assets</CardDescription>
                        </CardHeader>
                        <CardContent>
                            <Table>
                                <TableHeader>
                                    <TableRow>
                                        <TableHead>City</TableHead>
                                        <TableHead>Festival</TableHead>
                                        <TableHead>Type</TableHead>
                                        <TableHead>Language</TableHead>
                                        <TableHead className="text-right">ROI</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {recentCampaigns.length > 0 ? (
                                        recentCampaigns.slice(0, 5).map((item: any) => (
                                            <TableRow key={item.id}>
                                                <TableCell className="font-medium capitalize">{item.city}</TableCell>
                                                <TableCell className="capitalize">{item.festival?.replace(/_/g, " ")}</TableCell>
                                                <TableCell className="capitalize">{item.business_type}</TableCell>
                                                <TableCell className="capitalize">{item.language}</TableCell>
                                                <TableCell className="text-right">{item.expected_roi}x</TableCell>
                                            </TableRow>
                                        ))
                                    ) : (
                                        <TableRow>
                                            <TableCell colSpan={5} className="text-center text-muted-foreground py-8">
                                                No campaigns generated yet.
                                            </TableCell>
                                        </TableRow>
                                    )}
                                </TableBody>
                            </Table>
                        </CardContent>
                    </Card>
                </div>

                {/* 3. Automated Insights & Infrastructure Section */}
                <div className="space-y-6">
                    <FreeTierStatus />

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

