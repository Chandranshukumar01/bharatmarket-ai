"use client";

import React, { useState } from "react";
import { 
    Card, 
    CardContent, 
    CardHeader, 
    CardTitle, 
    CardDescription,
    CardFooter
} from "src/components/ui/card";
import { Badge } from "src/components/ui/badge";
import { Progress } from "src/components/ui/progress";
import { Button } from "src/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "src/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "src/components/ui/table";
import {
    BarChart,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer,
    Cell
} from "recharts";
import { Users, TrendingUp, AlertTriangle, RefreshCw, IndianRupee } from "lucide-react";
import { DashboardErrorBoundary } from "src/components/dashboard/error-boundary";

// Mock Data for RFM Segments
const SEGMENTS_DATA = [
    {
        id: "champions",
        name: "Champions",
        count: 1250,
        percentage: 25,
        revenue: 4500000,
        color: "#10b981", // Emerald
        description: "Bought recently, buy often and spend the most.",
        priority: "High",
    },
    {
        id: "loyal",
        name: "Loyal Customers",
        count: 1800,
        percentage: 36,
        revenue: 3200000,
        color: "#3b82f6", // Blue
        description: "Buy on a regular basis. Responsive to promotions.",
        priority: "Medium",
    },
    {
        id: "attention",
        name: "Need Attention",
        count: 850,
        percentage: 17,
        revenue: 950000,
        color: "#f59e0b", // Amber
        description: "Above average recency, frequency and monetary values.",
        priority: "Medium",
    },
    {
        id: "at_risk",
        name: "At Risk",
        count: 600,
        percentage: 12,
        revenue: 420000,
        color: "#f97316", // Orange
        description: "Spent big money and purchased often. But long time ago.",
        priority: "High",
    },
    {
        id: "lost",
        name: "Lost",
        count: 500,
        percentage: 10,
        revenue: 120000,
        color: "#ef4444", // Red
        description: "Lowest recency, frequency and monetary scores.",
        priority: "Low",
    }
];

// Mock Customers Data
const MOCK_CUSTOMERS = [
    { id: "CUST-001", name: "Rajesh Kumar", segment: "Champions", lastPurchase: "2 days ago", totalSpent: 45000 },
    { id: "CUST-002", name: "Priya Sharma", segment: "Champions", lastPurchase: "1 week ago", totalSpent: 38000 },
    { id: "CUST-003", name: "Amit Patel", segment: "Loyal Customers", lastPurchase: "2 weeks ago", totalSpent: 12500 },
    { id: "CUST-004", name: "Sneha Reddy", segment: "At Risk", lastPurchase: "3 months ago", totalSpent: 28000 },
    { id: "CUST-005", name: "Vikram Singh", segment: "Need Attention", lastPurchase: "1 month ago", totalSpent: 8500 },
];

export default function SegmentationDashboard() {
    const [selectedSegment, setSelectedSegment] = useState(SEGMENTS_DATA[0].id);
    const [isCalculating, setIsCalculating] = useState(false);

    // 2026 Best Practice: Explicit Data Boundary for Synthetic Data
    const isDemoMode = process.env.NEXT_PUBLIC_DEMO_MODE !== 'false';
    const activeSegmentData = SEGMENTS_DATA.find(s => s.id === selectedSegment) || SEGMENTS_DATA[0];

    const handleRecalculate = () => {
        setIsCalculating(true);
        setTimeout(() => setIsCalculating(false), 2000);
    };

    const formatINR = (value: number) => {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR',
            maximumFractionDigits: 0
        }).format(value);
    };

    return (
        <div className="p-4 md:p-6 lg:p-8 space-y-6">
            {/* Header */}
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
                <div>
                    <h2 className="text-2xl md:text-3xl font-bold tracking-tight">Customer Segmentation</h2>
                    <p className="text-muted-foreground">RFM analysis to identify your most valuable customers.</p>
                </div>
                <Button 
                    onClick={handleRecalculate} 
                    disabled={isCalculating || isDemoMode}
                    className="flex items-center gap-2"
                >
                    <RefreshCw className={`h-4 w-4 ${isCalculating ? "animate-spin" : ""}`} />
                    {isCalculating ? "Calculating RFM..." : "Recalculate RFM"}
                </Button>
            </div>

            {isDemoMode && (
                <div className="bg-amber-100 border border-amber-300 text-amber-800 dark:bg-amber-900/30 dark:border-amber-700 dark:text-amber-200 px-4 py-3 rounded-md flex items-center gap-3 w-full">
                    <AlertTriangle className="h-5 w-5" />
                    <div>
                        <p className="font-medium text-sm">⚠️ DEMO DATA - SYNTHETIC SEGMENTS</p>
                        <p className="text-xs mt-1">This dashboard is currently displaying AI-generated synthetic data. It is not connected to live analytics.</p>
                    </div>
                </div>
            )}

            {/* Segment Cards Grid */}
            <DashboardErrorBoundary title="Market Segments">
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
                    {SEGMENTS_DATA.map((segment) => (
                        <Card 
                            key={segment.id} 
                            className={`cursor-pointer transition-all hover:shadow-md ${selectedSegment === segment.id ? 'ring-2 ring-primary border-primary' : ''}`}
                            onClick={() => setSelectedSegment(segment.id)}
                        >
                            <CardHeader className="pb-2">
                                <CardTitle className="text-sm font-medium flex justify-between items-center">
                                    {segment.name}
                                    <Badge variant={segment.priority === 'High' ? 'destructive' : segment.priority === 'Medium' ? 'default' : 'secondary'} className="text-[10px]">
                                        {segment.priority}
                                    </Badge>
                                </CardTitle>
                            </CardHeader>
                            <CardContent>
                                <div className="text-2xl font-bold">{segment.count.toLocaleString()}</div>
                                <p className="text-xs text-muted-foreground mt-1 mb-3">
                                    {formatINR(segment.revenue)} revenue
                                </p>
                                <Progress value={segment.percentage} className="h-1.5" style={{ '--progress-background': segment.color } as React.CSSProperties} indicatorColor={segment.color} />
                                <p className="text-xs text-right mt-1 text-muted-foreground">{segment.percentage}% of total</p>
                            </CardContent>
                        </Card>
                    ))}
                </div>
            </DashboardErrorBoundary>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* RFM Distribution Chart */}
                <DashboardErrorBoundary title="Distribution Chart">
                    <Card className="lg:col-span-1">
                        <CardHeader>
                            <CardTitle>Segment Distribution</CardTitle>
                            <CardDescription>Customer count by RFM segment</CardDescription>
                        </CardHeader>
                        <CardContent className="h-[300px]">
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart
                                    data={SEGMENTS_DATA}
                                    layout="vertical"
                                    margin={{ top: 5, right: 30, left: 20, bottom: 5 }}
                                >
                                    <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={false} />
                                    <XAxis type="number" hide />
                                    <YAxis dataKey="name" type="category" axisLine={false} tickLine={false} width={100} fontSize={12} />
                                    <Tooltip 
                                        formatter={(value: any) => [value?.toLocaleString() || '0', 'Customers']}
                                        cursor={{ fill: 'transparent' }}
                                    />
                                    <Bar dataKey="count" radius={[0, 4, 4, 0]} barSize={20}>
                                        {SEGMENTS_DATA.map((entry, index) => (
                                            <Cell key={`cell-${index}`} fill={entry.color} />
                                        ))}
                                    </Bar>
                                </BarChart>
                            </ResponsiveContainer>
                        </CardContent>
                    </Card>
                </DashboardErrorBoundary>

                {/* Detail Panel */}
                <DashboardErrorBoundary title="Segment Details">
                    <Card className="lg:col-span-2">
                    <CardHeader className="pb-3">
                        <div className="flex items-center gap-3">
                            <div className="w-4 h-4 rounded-full" style={{ backgroundColor: activeSegmentData.color }} />
                            <div>
                                <CardTitle>{activeSegmentData.name} Details</CardTitle>
                                <CardDescription>{activeSegmentData.description}</CardDescription>
                            </div>
                        </div>
                    </CardHeader>
                    <CardContent>
                        <Tabs defaultValue="overview" className="w-full">
                            <TabsList className="mb-4">
                                <TabsTrigger value="overview">Overview</TabsTrigger>
                                <TabsTrigger value="customers">Customers</TabsTrigger>
                                <TabsTrigger value="campaigns">Recommended Campaigns</TabsTrigger>
                            </TabsList>
                            
                            <TabsContent value="overview" className="space-y-4">
                                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                                    <div className="p-4 border rounded-lg bg-card text-card-foreground shadow-sm">
                                        <div className="flex flex-row items-center justify-between space-y-0 pb-2">
                                            <p className="tracking-tight text-sm font-medium">Segment Revenue</p>
                                            <IndianRupee className="h-4 w-4 text-muted-foreground" />
                                        </div>
                                        <div className="text-2xl font-bold">{formatINR(activeSegmentData.revenue)}</div>
                                        <p className="text-xs text-muted-foreground mt-1">
                                            +12% from last month
                                        </p>
                                    </div>
                                    <div className="p-4 border rounded-lg bg-card text-card-foreground shadow-sm">
                                        <div className="flex flex-row items-center justify-between space-y-0 pb-2">
                                            <p className="tracking-tight text-sm font-medium">Avg. Order Value</p>
                                            <TrendingUp className="h-4 w-4 text-muted-foreground" />
                                        </div>
                                        <div className="text-2xl font-bold">{formatINR(activeSegmentData.revenue / activeSegmentData.count)}</div>
                                        <p className="text-xs text-muted-foreground mt-1">
                                            Solid purchasing power
                                        </p>
                                    </div>
                                    <div className="p-4 border rounded-lg bg-card text-card-foreground shadow-sm">
                                        <div className="flex flex-row items-center justify-between space-y-0 pb-2">
                                            <p className="tracking-tight text-sm font-medium">Customer Count</p>
                                            <Users className="h-4 w-4 text-muted-foreground" />
                                        </div>
                                        <div className="text-2xl font-bold">{activeSegmentData.count.toLocaleString()}</div>
                                        <p className="text-xs text-muted-foreground mt-1">
                                            {activeSegmentData.percentage}% of total base
                                        </p>
                                    </div>
                                </div>
                            </TabsContent>
                            
                            <TabsContent value="customers">
                                <div className="rounded-md border">
                                    <Table>
                                        <TableHeader>
                                            <TableRow>
                                                <TableHead>Customer ID</TableHead>
                                                <TableHead>Name</TableHead>
                                                <TableHead>Last Purchase</TableHead>
                                                <TableHead className="text-right">Total Spent</TableHead>
                                            </TableRow>
                                        </TableHeader>
                                        <TableBody>
                                            {MOCK_CUSTOMERS.filter(c => c.segment === activeSegmentData.name).length > 0 ? (
                                                MOCK_CUSTOMERS.filter(c => c.segment === activeSegmentData.name).map((customer) => (
                                                    <TableRow key={customer.id}>
                                                        <TableCell className="font-medium">{customer.id}</TableCell>
                                                        <TableCell>{customer.name}</TableCell>
                                                        <TableCell>{customer.lastPurchase}</TableCell>
                                                        <TableCell className="text-right">{formatINR(customer.totalSpent)}</TableCell>
                                                    </TableRow>
                                                ))
                                            ) : (
                                                <TableRow>
                                                    <TableCell colSpan={4} className="h-24 text-center">
                                                        No visible mock customers in this segment for demo.
                                                    </TableCell>
                                                </TableRow>
                                            )}
                                        </TableBody>
                                    </Table>
                                </div>
                            </TabsContent>

                            <TabsContent value="campaigns">
                                <div className="flex flex-col items-center justify-center p-8 text-center border rounded-lg border-dashed">
                                    <AlertTriangle className="h-8 w-8 text-amber-500 mb-3" />
                                    <h3 className="text-lg font-medium">AI Campaign Engine</h3>
                                    <p className="text-sm text-muted-foreground mt-1 max-w-sm">
                                        Generate a targeted campaign specifically for {activeSegmentData.name} using the AI auto-optimizer.
                                    </p>
                                    <Button className="mt-4">Generate Campaign</Button>
                                </div>
                            </TabsContent>
                        </Tabs>
                    </CardContent>
                </Card>
            </DashboardErrorBoundary>
            </div>
        </div>
    );
}
