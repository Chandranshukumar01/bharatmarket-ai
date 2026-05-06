"use client";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../ui/card";
import { Lightbulb, Loader2 } from "lucide-react";
import { Insight } from "src/lib/insight-engine";

interface PerformanceInsightsProps {
    insights: Insight[];
    loading: boolean;
}

export function PerformanceInsights({ insights, loading }: PerformanceInsightsProps) {
    return (
        <Card>
            <CardHeader>
                <div className="flex items-center gap-2">
                    <Lightbulb className="h-5 w-5 text-yellow-500" />
                    <CardTitle>Performance Insights</CardTitle>
                </div>
                <CardDescription>AI-generated growth recommendations</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
                {loading ? (
                    <div className="flex justify-center py-8">
                        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                    </div>
                ) : insights.length > 0 ? (
                    insights.slice(0, 4).map((insight, idx) => (
                        <div key={idx} className={`p-4 rounded-lg border-l-4 ${insight.severity === 'critical' ? 'bg-red-600/10 border-red-600' :
                            insight.severity === 'high' ? 'bg-destructive/10 border-destructive' :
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
    );
}
