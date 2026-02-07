"use client";
import {
    LineChart,
    Line,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer,
    BarChart,
    Bar,
    Cell,
    PieChart,
    Pie,
    Legend
} from "recharts";
import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    CardDescription
} from "../../components/ui/card";

// Placeholder for trend data (Backend enhancement needed for historical trends)
const defaultLineData = [
    { name: "Day 1", score: 85 },
    { name: "Day 2", score: 88 },
    { name: "Day 3", score: 92 },
    { name: "Day 4", score: 90 },
    { name: "Day 5", score: 94 },
    { name: "Day 6", score: 96 },
    { name: "Day 7", score: 95 },
];

const COLORS = ["#8b5cf6", "#06b6d4", "#f97316", "#22c55e", "#ec4899", "#eab308"];

interface PerformanceChartsProps {
    cityData?: any[];
    businessData?: any[];
}

// Empty state component for when there's no data
function EmptyState({ message }: { message: string }) {
    return (
        <div className="h-[300px] flex flex-col items-center justify-center text-muted-foreground border-2 border-dashed rounded-lg">
            <svg
                className="h-12 w-12 mb-3 opacity-30"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
            >
                <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={1.5}
                    d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"
                />
            </svg>
            <p className="text-sm">{message}</p>
            <p className="text-xs mt-1 opacity-70">Generate campaigns to see data here</p>
        </div>
    );
}

export function PerformanceCharts({ cityData = [], businessData = [] }: PerformanceChartsProps) {
    const hasCityData = cityData && cityData.length > 0;
    const hasBusinessData = businessData && businessData.length > 0;

    return (
        <div className="grid gap-4 md:grid-cols-2">
            {/* Cultural Safety Score Trend - Line Chart */}
            <Card>
                <CardHeader>
                    <CardTitle>Cultural Safety Score Trend</CardTitle>
                    <CardDescription>
                        Average expert alignment score over the past 7 days.
                    </CardDescription>
                </CardHeader>
                <CardContent className="pl-2">
                    <div className="h-[300px]">
                        <ResponsiveContainer width="100%" height="100%">
                            <LineChart data={defaultLineData}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis
                                    dataKey="name"
                                    stroke="#888888"
                                    fontSize={12}
                                    tickLine={false}
                                    axisLine={false}
                                />
                                <YAxis
                                    stroke="#888888"
                                    fontSize={12}
                                    tickLine={false}
                                    axisLine={false}
                                    tickFormatter={(value) => `${value}%`}
                                />
                                <Tooltip />
                                <Line
                                    type="monotone"
                                    dataKey="score"
                                    stroke="#8b5cf6"
                                    strokeWidth={2}
                                    activeDot={{ r: 8 }}
                                />
                            </LineChart>
                        </ResponsiveContainer>
                    </div>
                </CardContent>
            </Card>

            {/* City Distribution - Pie Chart */}
            <Card>
                <CardHeader>
                    <CardTitle>City Distribution</CardTitle>
                    <CardDescription>
                        Campaign volume by target city.
                    </CardDescription>
                </CardHeader>
                <CardContent>
                    {hasCityData ? (
                        <div className="h-[300px]">
                            <ResponsiveContainer width="100%" height="100%">
                                <PieChart>
                                    <Pie
                                        data={cityData}
                                        cx="50%"
                                        cy="50%"
                                        innerRadius={60}
                                        outerRadius={90}
                                        paddingAngle={5}
                                        dataKey="value"
                                        label={({ name, percent = 0 }) => `${name} (${(percent * 100).toFixed(0)}%)`}
                                        labelLine={false}
                                    >
                                        {cityData.map((entry, index) => (
                                            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                        ))}
                                    </Pie>
                                    <Tooltip />
                                </PieChart>
                            </ResponsiveContainer>
                        </div>
                    ) : (
                        <EmptyState message="No city data available" />
                    )}
                </CardContent>
            </Card>

            {/* Expected ROI by Business Type - Bar Chart */}
            <Card className="col-span-1 md:col-span-2 lg:col-span-1">
                <CardHeader>
                    <CardTitle>Expected ROI by Business Type</CardTitle>
                    <CardDescription>
                        Projected revenue multiplier based on historical festival uplift.
                    </CardDescription>
                </CardHeader>
                <CardContent>
                    {hasBusinessData ? (
                        <div className="h-[300px]">
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart data={businessData}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                    <XAxis
                                        dataKey="name"
                                        stroke="#888888"
                                        fontSize={12}
                                        tickLine={false}
                                        axisLine={false}
                                    />
                                    <YAxis
                                        stroke="#888888"
                                        fontSize={12}
                                        tickLine={false}
                                        axisLine={false}
                                        tickFormatter={(value) => `${value}x`}
                                    />
                                    <Tooltip />
                                    <Bar
                                        dataKey="roi"
                                        fill="#8b5cf6"
                                        radius={[4, 4, 0, 0]}
                                    />
                                </BarChart>
                            </ResponsiveContainer>
                        </div>
                    ) : (
                        <EmptyState message="No business ROI data available" />
                    )}
                </CardContent>
            </Card>
        </div>
    );
}
