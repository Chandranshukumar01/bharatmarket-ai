"use client";

import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { History as HistoryIcon, MapPin, TrendingUp, BarChart3 } from "lucide-react";

interface StatsCardsProps {
    stats: {
        totalCampaigns: number;
        uniqueCitiesCount: number;
        avgRoi: string;
        avgCulturalScore: number;
    };
}

export function StatsCards({ stats }: StatsCardsProps) {
    return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
            <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardTitle className="text-sm font-medium">Total Campaigns</CardTitle>
                    <HistoryIcon className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                    <div className="text-2xl font-bold">{stats.totalCampaigns}</div>
                    <p className="text-xs text-muted-foreground">Aggregated across all cities</p>
                </CardContent>
            </Card>

            <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardTitle className="text-sm font-medium">Active Cities</CardTitle>
                    <MapPin className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                    <div className="text-2xl font-bold">{stats.uniqueCitiesCount}</div>
                    <p className="text-xs text-muted-foreground">Strategic regional coverage</p>
                </CardContent>
            </Card>

            <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardTitle className="text-sm font-medium">Avg. ROI</CardTitle>
                    <TrendingUp className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                    <div className="text-2xl font-bold">{stats.avgRoi}x</div>
                    <p className="text-xs text-muted-foreground">Performance score</p>
                </CardContent>
            </Card>

            <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <CardTitle className="text-sm font-medium">Safety Score</CardTitle>
                    <BarChart3 className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                    <div className="text-2xl font-bold">{stats.avgCulturalScore}%</div>
                    <p className="text-xs text-muted-foreground">Cultural alignment avg</p>
                </CardContent>
            </Card>
        </div>
    );
}
