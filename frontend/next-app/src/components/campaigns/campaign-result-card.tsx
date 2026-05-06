"use client";

import { Card, CardContent, CardHeader } from "../../components/ui/card";
import { Badge } from "../../components/ui/badge";
import { CheckCircle2, AlertCircle, Clock, Zap } from "lucide-react";

interface CampaignResultProps {
    res: {
        status: string;
        language?: string;
        error?: string;
        data?: {
            message?: string;
            is_demo_mode?: boolean;
            cultural_score?: number;
            expected_roi?: number;
            validation?: {
                insights?: string[];
            };
        };
    };
    optimizeRevenue: boolean;
}

export function CampaignResultCard({ res, optimizeRevenue }: CampaignResultProps) {
    return (
        <Card className="border-l-4 border-l-violet-500 overflow-hidden animate-in fade-in slide-in-from-right-4 duration-500">
            <CardHeader className="bg-muted/50 py-3">
                <div className="flex justify-between items-center">
                    <div className="flex items-center gap-2">
                        <Badge>{res.language?.toUpperCase() || "UNKNOWN"}</Badge>
                        {res.data?.is_demo_mode && (
                            <Badge variant="outline" className="bg-amber-100 text-amber-700 border-amber-300 dark:bg-amber-950 dark:text-amber-400 dark:border-amber-700">
                                DEMO
                            </Badge>
                        )}
                    </div>
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                        {res.status === "success" ? (
                            <>
                                <CheckCircle2 className="h-3 w-3 text-emerald-500" />
                                {res.data?.is_demo_mode ? "Demo fallback" : "Generated successfully"}
                            </>
                        ) : (
                            <>
                                <AlertCircle className="h-3 w-3 text-destructive" />
                                Error occurred
                            </>
                        )}
                    </div>
                </div>
            </CardHeader>
            <CardContent className="pt-4">
                <p className="whitespace-pre-wrap text-sm leading-relaxed italic text-zinc-700 dark:text-zinc-300">
                    &quot;{res.data?.message || res.error || "No message"}&quot;
                </p>

                {res.status === "success" && res.data?.cultural_score && (
                    <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                        <div className="bg-emerald-50 dark:bg-emerald-950/20 p-2 rounded">
                            <span className="text-muted-foreground block">Cultural Score</span>
                            <span className="font-bold text-emerald-700 dark:text-emerald-400">
                                {(res.data.cultural_score * 100).toFixed(1)}%
                            </span>
                        </div>
                        <div className="bg-blue-50 dark:bg-blue-950/20 p-2 rounded">
                            <span className="text-muted-foreground block">Exp. ROI</span>
                            <span className="font-bold text-blue-700 dark:text-blue-400">
                                {res.data.expected_roi}x
                            </span>
                        </div>
                    </div>
                )}

                {res.status === "success" && res.data?.validation?.insights && res.data.validation.insights.length > 0 && (
                    <div className="mt-4 space-y-1">
                        <span className="text-xs font-semibold text-muted-foreground">Cultural Insights:</span>
                        <ul className="text-[11px] space-y-0.5 list-disc list-inside text-muted-foreground">
                            {res.data.validation.insights.map((insight: string, idx: number) => (
                                <li key={idx}>{insight}</li>
                            ))}
                        </ul>
                    </div>
                )}

                {res.status === "success" && optimizeRevenue && (
                    <div className="mt-4 pt-4 border-t space-y-3">
                        <div className="flex items-center justify-between text-[11px]">
                            <div className="flex items-center gap-1.5 text-amber-600 dark:text-amber-400 font-medium">
                                <Zap className="h-3.5 w-3.5" />
                                Dynamic Pricing
                            </div>
                            <Badge variant="outline" className="text-[10px] h-5 bg-amber-50 dark:bg-amber-950/30">
                                +12% Conv.
                            </Badge>
                        </div>
                        <div className="flex items-center justify-between text-[11px]">
                            <div className="flex items-center gap-1.5 text-blue-600 dark:text-blue-400 font-medium">
                                <Clock className="h-3.5 w-3.5" />
                                Smart Send Time
                            </div>
                            <span className="text-muted-foreground font-semibold">19:30 IST</span>
                        </div>
                        <p className="text-[10px] text-muted-foreground italic bg-muted/30 p-2 rounded">
                            &quot;Optimized for Price Sensitive segment. Suggested free shipping over 20% discount to protect margins.&quot;
                        </p>
                    </div>
                )}
            </CardContent>
        </Card>
    );
}
