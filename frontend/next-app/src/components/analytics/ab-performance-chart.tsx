"use client";

import { useEffect, useState } from "react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";
import { useApiClient } from "src/lib/api-client";
import { useAuth } from "@clerk/nextjs";

interface ABMetricsItem {
    name: string;
    "BharatMarket AI": number;
    "Generic LLM": number;
    "Human Junior": number;
}

export default function ABPerformanceChart() {
    const [isMounted, setIsMounted] = useState(false);
    const [data, setData] = useState<ABMetricsItem[]>([]);
    const [loading, setLoading] = useState(true);
    const { isSignedIn } = useAuth();
    const api = useApiClient();

    useEffect(() => {
                setIsMounted(true);
        const fetchData = async () => {
            if (!isSignedIn) return;
            try {
                const res = await api.get<ABMetricsItem[]>("/analytics/metrics/ab-testing");
                if (res && Array.isArray(res)) {
                    setData(res);
                } else {
                    // Fallback to demo data if API returns empty or invalid
                    setData([
                        {
                            name: "Cultural Accuracy",
                            "BharatMarket AI": 94,
                            "Generic LLM": 58,
                            "Human Junior": 82
                        },
                        {
                            name: "Engagement Rate",
                            "BharatMarket AI": 8.5,
                            "Generic LLM": 4.2,
                            "Human Junior": 6.1
                        },
                        {
                            name: "Conversion ROI",
                            "BharatMarket AI": 4.2,
                            "Generic LLM": 1.5,
                            "Human Junior": 2.8
                        }
                    ]);
                }
            } catch (error) {
                console.error("Failed to fetch AB performance data:", error);
            } finally {
                                setLoading(false);
            }
        };
        fetchData();
    }, [isSignedIn, api]);

    if (loading) {
        return <div className="h-[400px] w-full bg-muted/20 animate-pulse rounded" />;
    }

    return (
        <div className="h-[400px] w-full mt-4 min-h-[400px]">
            {isMounted ? (
                <ResponsiveContainer width="100%" height="100%" className="min-h-[400px]">
                    <BarChart data={data} margin={{ top: 20, right: 30, left: 20, bottom: 5 }} className="min-h-[400px]">
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="name" fontSize={12} tickLine={false} axisLine={false} />
                        <YAxis fontSize={12} tickLine={false} axisLine={false} />
                        <Tooltip
                            contentStyle={{ borderRadius: "8px", border: "none", boxShadow: "0 4px 12px rgba(0,0,0,0.1)" }}
                            cursor={{ fill: 'transparent' }}
                        />
                        <Legend />
                        <Bar dataKey="Generic LLM" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="Human Junior" fill="#60a5fa" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="BharatMarket AI" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                    </BarChart>
                </ResponsiveContainer>
            ) : (
                <div className="h-full w-full bg-muted/20 animate-pulse rounded" />
            )}
        </div>
    );
}
