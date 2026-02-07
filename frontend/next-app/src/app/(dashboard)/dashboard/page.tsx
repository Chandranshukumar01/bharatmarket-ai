"use client";

import { useEffect, useState, useMemo } from "react";
import { useAuth } from "@clerk/nextjs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../../../components/ui/card";
import {
    BarChart3,
    History as HistoryIcon,
    MapPin,
    TrendingUp,
    Loader2
} from "lucide-react";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "../../../components/ui/table";
import { PerformanceCharts } from "../../../components/analytics/performance-charts";

export default function DashboardPage() {
    const { getToken, isLoaded, isSignedIn } = useAuth();
    const [recentCampaigns, setRecentCampaigns] = useState<any[]>([]);
    const [chartData, setChartData] = useState<any>({ city_distribution: [], business_roi: [] });
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const fetchData = async () => {
            if (!isLoaded || !isSignedIn) return;

            try {
                const token = await getToken();
                const headers = { Authorization: `Bearer ${token}` };

                // 1. Fetch Recent Records
                const historyRes = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/history/campaigns?limit=10`, { headers });
                if (historyRes.ok) {
                    const data = await historyRes.json();
                    setRecentCampaigns(data.items || []);
                }

                // 2. Fetch Chart Data
                const chartsRes = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/metrics/charts`, { headers });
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

    // Compute stats from recent campaigns if chart data is empty
    const computedStats = useMemo(() => {
        const uniqueCities = new Set(recentCampaigns.map(c => c.city?.toLowerCase()).filter(Boolean));
        const uniqueBusinessTypes = new Set(recentCampaigns.map(c => c.business_type?.toLowerCase()).filter(Boolean));

        const avgRoi = recentCampaigns.length > 0
            ? recentCampaigns.reduce((sum, c) => sum + (c.expected_roi || 0), 0) / recentCampaigns.length
            : 0;

        // Build city distribution from recent campaigns if chart data is empty
        const cityDistribution = chartData.city_distribution?.length > 0
            ? chartData.city_distribution
            : Array.from(uniqueCities).map(city => {
                const count = recentCampaigns.filter(c => c.city?.toLowerCase() === city).length;
                return { name: (city as string).replace(/^\w/, c => c.toUpperCase()), value: count };
            });

        // Build business ROI from recent campaigns if chart data is empty
        const businessRoi = chartData.business_roi?.length > 0
            ? chartData.business_roi
            : Array.from(uniqueBusinessTypes).map(type => {
                const campaigns = recentCampaigns.filter(c => c.business_type?.toLowerCase() === type);
                const avgTypeRoi = campaigns.length > 0
                    ? campaigns.reduce((sum, c) => sum + (c.expected_roi || 0), 0) / campaigns.length
                    : 0;
                return { name: (type as string).replace(/^\w/, c => c.toUpperCase()), roi: parseFloat(avgTypeRoi.toFixed(1)) };
            });

        return {
            totalCampaigns: recentCampaigns.length,
            uniqueCitiesCount: uniqueCities.size,
            avgRoi: avgRoi.toFixed(1),
            cityDistribution,
            businessRoi
        };
    }, [recentCampaigns, chartData]);

    if (loading) {
        return (
            <div className="flex h-screen items-center justify-center">
                <Loader2 className="h-8 w-8 animate-spin text-primary" />
            </div>
        );
    }

    return (
        <div className="p-8">
            <h2 className="text-3xl font-bold mb-8">Dashboard Overview</h2>

            {/* Stats Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Total Campaigns</CardTitle>
                        <HistoryIcon className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{computedStats.totalCampaigns}</div>
                        <p className="text-xs text-muted-foreground">Recent records</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Active Cities</CardTitle>
                        <MapPin className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{computedStats.uniqueCitiesCount}</div>
                        <p className="text-xs text-muted-foreground">Targeted locations</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Avg. ROI</CardTitle>
                        <TrendingUp className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{computedStats.avgRoi}x</div>
                        <p className="text-xs text-muted-foreground">Expected return</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Business Types</CardTitle>
                        <BarChart3 className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{computedStats.businessRoi.length}</div>
                        <p className="text-xs text-muted-foreground">Categories covered</p>
                    </CardContent>
                </Card>
            </div>

            <div className="grid grid-cols-1 gap-4">
                {/* 1. Performance Charts (Dynamic Data) */}
                <PerformanceCharts
                    cityData={computedStats.cityDistribution}
                    businessData={computedStats.businessRoi}
                    culturalTrendData={[]}
                    dailyCounts={[]}
                />

                {/* 2. Recent Records (Real Data) */}
                <Card className="mt-4">
                    <CardHeader>
                        <CardTitle>Recent Records</CardTitle>
                        <CardDescription>Your latest campaign generations</CardDescription>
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
                                            No campaigns generated yet. Start a new campaign!
                                        </TableCell>
                                    </TableRow>
                                )}
                            </TableBody>
                        </Table>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}
