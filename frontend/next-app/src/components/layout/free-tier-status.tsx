"use client";

import { useEffect, useState, useCallback } from "react";
import { useAuth } from "@clerk/nextjs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "src/components/ui/card";
import { Progress } from "src/components/ui/progress";
import { Gauge, AlertTriangle, Info, RefreshCw } from "lucide-react";
import { cn } from "src/lib/utils";
import { useApiClient, API_ENDPOINTS } from "src/lib/api-client";

interface BudgetService {
    service: string;
    used: number;
    limit: number;
    percentage: number;
    status: "green" | "yellow" | "red";
    description: string;
    fallback: string;
    window: string;
}

export function FreeTierStatus() {
    const { isLoaded, isSignedIn } = useAuth();
    const [budget, setBudget] = useState<BudgetService[]>([]);
    const [loading, setLoading] = useState(true);
    const api = useApiClient();

    const fetchBudget = useCallback(async () => {
        if (!isLoaded || !isSignedIn) return;
        try {
            const data = await api.get<BudgetService[]>(API_ENDPOINTS.budget.status);
            if (data && Array.isArray(data)) {
                setBudget(data);
            }
        } catch (error) {
            console.error("Failed to fetch budget status:", error);
        } finally {
            setLoading(false);
        }
    }, [isLoaded, isSignedIn, api]);

    useEffect(() => {
        fetchBudget();
        // Refresh every 30 seconds
        const interval = setInterval(fetchBudget, 30000);
        return () => clearInterval(interval);
    }, [fetchBudget]);

    if (loading && budget.length === 0) return null;

    return (
        <Card className="border-l-4 border-l-amber-500 shadow-md overflow-hidden bg-gradient-to-br from-white to-amber-50/30 dark:from-zinc-950 dark:to-amber-950/5">
            <CardHeader className="pb-2">
                <div className="flex justify-between items-center">
                    <CardTitle className="text-sm font-bold flex items-center gap-2">
                        <Gauge className="h-4 w-4 text-amber-600" />
                        Infrastructure Budget
                    </CardTitle>
                    <button onClick={() => { setLoading(true); fetchBudget(); }} className="hover:rotate-180 transition-transform duration-500">
                        <RefreshCw className="h-3 w-3 text-muted-foreground" />
                    </button>
                </div>
                <CardDescription className="text-[10px]">
                    Transparent free-tier monitoring for Indian SMEs
                </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 pt-2">
                {budget.map((svc) => (
                    <div key={svc.service} className="space-y-1.5">
                        <div className="flex justify-between items-end">
                            <div className="space-y-0.5">
                                <span className="text-[11px] font-semibold capitalize flex items-center gap-1">
                                    {svc.description}
                                    {svc.status !== 'green' && (
                                        <AlertTriangle className={cn(
                                            "h-3 w-3",
                                            svc.status === 'red' ? "text-red-500" : "text-amber-500"
                                        )} />
                                    )}
                                </span>
                            </div>
                            <span className={cn(
                                "text-[10px] font-mono",
                                svc.status === 'red' ? "text-red-600 font-bold" :
                                svc.status === 'yellow' ? "text-amber-600" : "text-emerald-600"
                            )}>
                                {svc.used}/{svc.limit} {svc.window}
                            </span>
                        </div>
                        <Progress
                            value={svc.percentage}
                            className="h-1.5 bg-muted"
                        />
                        {svc.status !== 'green' && (
                            <div className={cn(
                                "text-[9px] p-1.5 rounded flex items-start gap-1.5",
                                svc.status === 'red' ? "bg-red-50 text-red-700 dark:bg-red-950/20" : "bg-amber-50 text-amber-700 dark:bg-amber-950/20"
                            )}>
                                <Info className="h-2.5 w-2.5 mt-0.5 shrink-0" />
                                <span>
                                    Limit near. Using fallback: <strong>{svc.fallback}</strong>. Normal service resets soon.
                                </span>
                            </div>
                        )}
                    </div>
                ))}
            </CardContent>
        </Card>
    );
}
