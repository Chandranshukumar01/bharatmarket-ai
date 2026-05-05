"use client";

import { useEffect, useState } from "react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";

const abData = [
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
];

export default function ABPerformanceChart() {
    const [isMounted, setIsMounted] = useState(false);
    useEffect(() => {
        setIsMounted(true);
    }, []);

    return (
        <div className="h-[400px] w-full mt-4 min-h-[400px]">
            {isMounted ? (
                <ResponsiveContainer width="100%" height="100%" className="min-h-[400px]">
                    <BarChart data={abData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }} className="min-h-[400px]">
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="name" fontSize={12} tickLine={false} axisLine={false} />
                        <YAxis fontSize={12} tickLine={false} axisLine={false} />
                        <Tooltip
                            contentStyle={{ borderRadius: "8px", border: "none", boxShadow: "0 4px 12px rgba(0,0,0,0.1)" }}
                            cursor={{ fill: "transparent" }}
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
