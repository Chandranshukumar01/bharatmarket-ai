"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "src/components/ui/card";
import { Badge } from "src/components/ui/badge";
import { Button } from "src/components/ui/button";
import { Progress } from "src/components/ui/progress";
import { ScrollArea } from "src/components/ui/scroll-area";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "src/components/ui/tabs";
import {
    Activity,
    HardDrive,
    Server,
    Trash2,
    RefreshCw,
    Database,
    Zap,
    CheckCircle2,
    XCircle
} from "lucide-react";
import { useDataCleanup } from "src/lib/data-cleanup-manager";
import { useEdgeMetrics } from "src/lib/edge-optimizer";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function SystemStatusContent() {
    const { reports, storageStats, isLoading: cleanupLoading, runCleanup } = useDataCleanup();
    const edgeMetrics = useEdgeMetrics() as Record<string, any>;
    const [activeTab, setActiveTab] = useState("overview");

    // Aggregate global edge metrics
    const globalMetrics = Object.values(edgeMetrics).reduce((acc: any, curr: any) => ({
        hits: acc.hits + curr.hits,
        misses: acc.misses + curr.misses,
        staleServed: acc.staleServed + curr.staleServed,
        total: acc.total + curr.hits + curr.misses + curr.staleServed
    }), { hits: 0, misses: 0, staleServed: 0, total: 0 });

    const hitRatio = globalMetrics.total > 0
        ? ((globalMetrics.hits + globalMetrics.staleServed) / globalMetrics.total) * 100
        : 0;

    const handleManualCleanup = async () => {
        await runCleanup();
    };

    return (
        <div className="p-8 space-y-8">
            <div className="flex justify-between items-start">
                <div>
                    <h2 className="text-3xl font-bold flex items-center gap-3">
                        <Activity className="h-8 w-8 text-blue-500" />
                        System Status
                    </h2>
                    <p className="text-muted-foreground mt-2">
                        Real-time monitoring of Edge Functions, Storage, and Background Tasks.
                    </p>
                </div>
                <Button variant="outline" onClick={handleManualCleanup} disabled={cleanupLoading}>
                    <RefreshCw className={`w-4 h-4 mr-2 ${cleanupLoading ? 'animate-spin' : ''}`} />
                    Run Maintenance
                </Button>
            </div>

            {/* Top Level Stats */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Edge Cache Hit Ratio</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold text-emerald-600">{hitRatio.toFixed(1)}%</div>
                        <Progress value={hitRatio} className="h-2 mt-2" indicatorClassName="bg-emerald-500" />
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Storage Usage</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold text-blue-600">
                            {storageStats.localStorage ? (storageStats.localStorage.percentage).toFixed(1) : 0}%
                        </div>
                        <p className="text-xs text-muted-foreground mt-1">Local Storage Limit</p>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Requests Served</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold text-violet-600">{globalMetrics.total}</div>
                        <div className="flex gap-2 mt-1 text-xs text-muted-foreground">
                            <span className="text-emerald-600">{globalMetrics.hits} hits</span>
                            <span>•</span>
                            <span className="text-amber-600">{globalMetrics.misses} misses</span>
                        </div>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">System Health</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold text-emerald-600 flex items-center gap-2">
                            <CheckCircle2 className="h-6 w-6" />
                            Optimal
                        </div>
                        <p className="text-xs text-muted-foreground mt-1">All systems operational</p>
                    </CardContent>
                </Card>
            </div>

            <Tabs defaultValue="overview" className="space-y-4">
                <TabsList>
                    <TabsTrigger value="overview">Overview</TabsTrigger>
                    <TabsTrigger value="storage">Storage & Cleanup</TabsTrigger>
                    <TabsTrigger value="edge">Edge Performance</TabsTrigger>
                </TabsList>

                <TabsContent value="overview" className="space-y-4">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        <Card>
                            <CardHeader>
                                <CardTitle className="flex items-center gap-2">
                                    <Zap className="h-5 w-5 text-yellow-500" />
                                    Recent Activity
                                </CardTitle>
                            </CardHeader>
                            <CardContent>
                                <ScrollArea className="h-[300px] pr-4">
                                    <div className="space-y-4">
                                        {reports.slice().reverse().map((report, i) => (
                                            <div key={i} className="flex gap-3 items-start p-3 rounded-lg bg-slate-50 dark:bg-slate-900">
                                                {report.success ? (
                                                    <CheckCircle2 className="h-5 w-5 text-emerald-500 mt-0.5" />
                                                ) : (
                                                    <XCircle className="h-5 w-5 text-red-500 mt-0.5" />
                                                )}
                                                <div className="space-y-1">
                                                    <p className="text-sm font-medium">{report.ruleId}</p>
                                                    <p className="text-xs text-muted-foreground">
                                                        Freed {(report.spaceFreed / 1024).toFixed(2)} KB • {new Date(report.timestamp).toLocaleTimeString()}
                                                    </p>
                                                </div>
                                            </div>
                                        ))}
                                        {reports.length === 0 && (
                                            <div className="text-center text-muted-foreground py-8">
                                                No recent maintenance logs.
                                            </div>
                                        )}
                                    </div>
                                </ScrollArea>
                            </CardContent>
                        </Card>

                        <Card>
                            <CardHeader>
                                <CardTitle className="flex items-center gap-2">
                                    <Server className="h-5 w-5 text-blue-500" />
                                    Resource Distribution
                                </CardTitle>
                            </CardHeader>
                            <CardContent>
                                <div className="space-y-6">
                                    <div className="space-y-2">
                                        <div className="flex justify-between text-sm">
                                            <span>Local Storage</span>
                                            <span className="text-muted-foreground">
                                                {storageStats.localStorage ? (storageStats.localStorage.used / 1024).toFixed(1) : 0} KB / 5 MB
                                            </span>
                                        </div>
                                        <Progress value={storageStats.localStorage?.percentage || 0} />
                                    </div>
                                    <div className="space-y-2">
                                        <div className="flex justify-between text-sm">
                                            <span>Cache Storage</span>
                                            <span className="text-muted-foreground">
                                                {storageStats.cache ? (storageStats.cache.used / 1024 / 1024).toFixed(1) : 0} MB / 100 MB
                                            </span>
                                        </div>
                                        <Progress value={storageStats.cache?.percentage || 0} className="bg-slate-100" indicatorClassName="bg-blue-500" />
                                    </div>
                                </div>
                            </CardContent>
                        </Card>
                    </div>
                </TabsContent>

                <TabsContent value="edge" className="space-y-4">
                    <Card>
                        <CardHeader>
                            <CardTitle>Edge Function Metrics</CardTitle>
                            <CardDescription>Performance by route pattern</CardDescription>
                        </CardHeader>
                        <CardContent>
                            <div className="space-y-4">
                                {Object.entries(edgeMetrics).map(([key, metric]: [string, any]) => (
                                    <div key={key} className="flex items-center justify-between p-4 border rounded-lg">
                                        <div className="space-y-1">
                                            <p className="font-medium font-mono text-sm">{key}</p>
                                            <p className="text-xs text-muted-foreground">
                                                Avg Latency: {metric.averageResponseTime?.toFixed(0)}ms
                                            </p>
                                        </div>
                                        <div className="flex gap-4 text-sm">
                                            <div className="text-center">
                                                <div className="font-bold text-emerald-600">{metric.hits}</div>
                                                <div className="text-xs text-muted-foreground">Hits</div>
                                            </div>
                                            <div className="text-center">
                                                <div className="font-bold text-amber-600">{metric.misses}</div>
                                                <div className="text-xs text-muted-foreground">Misses</div>
                                            </div>
                                            <div className="text-center">
                                                <div className="font-bold text-blue-600">{metric.staleServed}</div>
                                                <div className="text-xs text-muted-foreground">Stale</div>
                                            </div>
                                        </div>
                                    </div>
                                ))}
                                {Object.keys(edgeMetrics).length === 0 && (
                                    <div className="text-center py-8 text-muted-foreground">
                                        No edge metrics collected yet. Browse the app to generate traffic.
                                    </div>
                                )}
                            </div>
                        </CardContent>
                    </Card>
                </TabsContent>
            </Tabs>
        </div>
    );
}
