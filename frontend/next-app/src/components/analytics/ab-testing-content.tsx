"use client";

import { useEffect, useState } from 'react';
import dynamic from 'next/dynamic';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "src/components/ui/card";
import { Badge } from "src/components/ui/badge";
import { Button } from "src/components/ui/button";
import { ArrowUpRight, CheckCircle2, FlaskConical, Play, BarChart2 } from "lucide-react";
import { abTestingFramework, useABTest } from "src/lib/ab-testing-framework";

const ABPerformanceChart = dynamic(() => import("./ab-performance-chart"), {
    ssr: false,
    loading: () => <div className="h-[400px] w-full bg-slate-100 animate-pulse rounded-lg" />
});

// Demo Test ID
const DEMO_TEST_ID = "cultural_relevance_v1";

export default function ABTestingContent() {
    const [isInitialized, setIsInitialized] = useState(false);

    // Initialize demo test on mount
    useEffect(() => {
        try {
            const framework = abTestingFramework;
            const existingTest = framework.getTest(DEMO_TEST_ID);

            if (!existingTest) {
                framework.createTest({
                    name: "Cultural Relevance Uplift",
                    description: "Testing agentic cultural adaptation vs generic translation",
                    metric: "conversion_rate",
                    minimumSampleSize: 100,
                    significanceLevel: 0.05,
                    startDate: new Date().toISOString()
                });

                // Small delay to ensure test is created before adding variants
                setTimeout(() => {
                    try {
                        framework.addVariant(DEMO_TEST_ID, {
                            name: "Control (Generic)",
                            description: "Standard translation model",
                            config: { model: "gpt-3.5-turbo" },
                            createdAt: new Date().toISOString()
                        });

                        framework.addVariant(DEMO_TEST_ID, {
                            name: "Test (Agentic)",
                            description: "BharatMarket AI Cultural Agents",
                            config: { model: "gemini-1.5", agents: true },
                            createdAt: new Date().toISOString()
                        });

                        framework.startTest(DEMO_TEST_ID);
                        setIsInitialized(true);
                    } catch (err) {
                        console.error("Error adding variants:", err);
                    }
                }, 100);
            } else {
                // Moving to next tick to avoid "synchronous within effect" error
                const timeout = setTimeout(() => setIsInitialized(true), 0);
                return () => clearTimeout(timeout);
            }
        } catch (err) {
            console.error("Error initializing test:", err);
        }
    }, []);

    const { test, isLoading, recordImpression, recordConversion } = useABTest(DEMO_TEST_ID);

    if (!isInitialized || isLoading || !test) {
        return <div className="p-8 animate-pulse">Loading experiments...</div>;
    }

    const control = test.variants[0];
    const variant = test.variants[1];

    // Guard against missing variants or zero rates
    const uplift = (control && variant && control.conversionRate > 0)
        ? ((variant.conversionRate - control.conversionRate) / control.conversionRate * 100).toFixed(1)
        : "0.0";

    const confidence = test.results
        ? ((1 - (test.results.pValue || 0)) * 100).toFixed(1)
        : "0.0";

    const simulateTraffic = () => {
        if (!control || !variant) return;

        // Simulate 50 new visits
        for (let i = 0; i < 50; i++) {
            recordImpression(control.id);
            if (Math.random() < 0.02) recordConversion(control.id);

            recordImpression(variant.id);
            if (Math.random() < 0.04) recordConversion(variant.id);
        }
    };

    return (
        <div className="p-8 space-y-8">
            <div className="flex justify-between items-start">
                <div>
                    <h2 className="text-3xl font-bold flex items-center gap-3">
                        <FlaskConical className="h-8 w-8 text-violet-500" />
                        A/B Testing Experiments
                    </h2>
                    <p className="text-muted-foreground mt-2">
                        Live comparison of BharatMarket AI against baseline models.
                    </p>
                </div>
                <div className="flex gap-4">
                    <Button variant="outline" onClick={simulateTraffic}>
                        <Play className="w-4 h-4 mr-2" />
                        Simulate Traffic
                    </Button>
                    <Badge variant="outline" className="text-emerald-600 border-emerald-500/20 bg-emerald-500/10 px-4 py-1 h-9 flex items-center">
                        <CheckCircle2 className="w-4 h-4 mr-2" />
                        Experiment Active
                    </Badge>
                </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Conversion Uplift</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-4xl font-bold text-emerald-600">+{uplift}%</div>
                        <p className="text-xs text-muted-foreground mt-1">
                            <span className="text-emerald-600 font-medium flex items-center">
                                <ArrowUpRight className="h-3 w-3 mr-1" />
                                vs Control Group
                            </span>
                        </p>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Total Sample Size</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-4xl font-bold text-blue-600">
                            {((control?.impressions || 0) + (variant?.impressions || 0)).toLocaleString()}
                        </div>
                        <div className="flex items-center gap-2 mt-2">
                            <Badge variant="secondary">Control: {control?.impressions || 0}</Badge>
                            <Badge className="bg-violet-500">Test: {variant?.impressions || 0}</Badge>
                        </div>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Statistical Confidence</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-4xl font-bold text-violet-600">{confidence}%</div>
                        <p className="text-xs text-muted-foreground mt-1">
                            {test.results?.significance ? 'Statistically Significant' : 'Gathering more data...'}
                        </p>
                    </CardContent>
                </Card>
            </div>

            <Card className="col-span-4">
                <CardHeader>
                    <CardTitle>Real-Time Performance</CardTitle>
                    <CardDescription>
                        Cumulative conversion rates over time
                    </CardDescription>
                </CardHeader>
                <CardContent>
                    <ABPerformanceChart />
                </CardContent>
            </Card>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Card>
                    <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                            <BarChart2 className="h-5 w-5" />
                            Variant Details
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <div className="p-4 bg-muted/30 rounded-lg border">
                            <div className="flex justify-between items-center mb-2">
                                <span className="font-semibold">{control?.name || "Control"}</span>
                                <Badge variant="secondary">Baseline</Badge>
                            </div>
                            <div className="grid grid-cols-2 gap-4 text-sm">
                                <div>conv. rate: {((control?.conversionRate || 0) * 100).toFixed(2)}%</div>
                                <div>conversions: {control?.conversions || 0}</div>
                            </div>
                        </div>
                        <div className="p-4 bg-violet-500/5 rounded-lg border border-violet-500/20">
                            <div className="flex justify-between items-center mb-2">
                                <span className="font-semibold text-violet-600 dark:text-violet-400">{variant?.name || "Test"}</span>
                                <Badge className="bg-violet-500">Active</Badge>
                            </div>
                            <div className="grid grid-cols-2 gap-4 text-sm">
                                <div>conv. rate: {((variant?.conversionRate || 0) * 100).toFixed(2)}%</div>
                                <div>conversions: {variant?.conversions || 0}</div>
                            </div>
                        </div>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader>
                        <CardTitle>AI Insights</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        {test.results?.recommendations?.map((rec: string, i: number) => (
                            <div key={i} className="flex gap-3 items-start">
                                <CheckCircle2 className="h-5 w-5 text-emerald-500 shrink-0 mt-0.5" />
                                <p className="text-sm text-muted-foreground">{rec}</p>
                            </div>
                        ))}
                        {!test.results && (
                            <p className="text-sm text-muted-foreground italic">
                                Collecting sufficient data for insights...
                            </p>
                        )}
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}
