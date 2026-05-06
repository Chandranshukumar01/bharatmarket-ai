"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { formatDistanceToNow } from "date-fns";
import { Eye, CheckCircle2, Download } from "lucide-react";

import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "../../components/ui/table";
import {
    Sheet,
    SheetContent,
    SheetHeader,
    SheetTitle,
    SheetDescription,
} from "../../components/ui/sheet";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ScrollArea } from "../../components/ui/scroll-area";
import { useApiClient, API_ENDPOINTS } from "../../lib/api-client";

interface CampaignItem {
    id: string;
    city: string;
    festival: string;
    business_type: string;
    language: string;
    message: string;
    cultural_score: number;
    expected_roi: number;
    is_demo_mode?: boolean;
    budget: number;
    created_at: string;
}

export function HistoryTable() {
    const { isLoaded, isSignedIn } = useAuth();
    const [data, setData] = useState<CampaignItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [selectedCampaign, setSelectedCampaign] = useState<CampaignItem | null>(null);
    const api = useApiClient();

    useEffect(() => {
        const fetchData = async () => {
            if (!isLoaded || !isSignedIn) {
                setLoading(false);
                return;
            }

            try {
                const result = await api.get<{ items: CampaignItem[] }>(API_ENDPOINTS.history.campaigns);
                if (result) {
                    setData(result.items || []);
                }
            } catch (error) {
                console.error("Failed to fetch history", error);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [isLoaded, isSignedIn, api]);

    if (loading) {
        return (
            <div className="space-y-4">
                {[1, 2, 3, 4, 5].map((i) => (
                    <div key={i} className="h-12 w-full bg-muted animate-pulse rounded" />
                ))}
            </div>
        );
    }

    return (
        <>
            <div className="rounded-md border bg-white dark:bg-zinc-950 shadow-sm overflow-hidden">
                <Table>
                    <TableHeader className="bg-muted/50">
                        <TableRow>
                            <TableHead className="font-bold">Date</TableHead>
                            <TableHead className="font-bold">Campaign</TableHead>
                            <TableHead className="font-bold">City</TableHead>
                            <TableHead className="text-right font-bold">ROI</TableHead>
                            <TableHead className="text-right font-bold">Actions</TableHead>
                        </TableRow>
                    </TableHeader>
                    <TableBody>
                        {data.length === 0 ? (
                            <TableRow>
                                <TableCell colSpan={5} className="text-center py-10 text-muted-foreground">
                                    No campaigns generated yet.
                                </TableCell>
                            </TableRow>
                        ) : (
                            data.map((row) => (
                                <TableRow key={row.id} className="hover:bg-muted/30 transition-colors">
                                    <TableCell className="text-xs text-muted-foreground">
                                        {formatDistanceToNow(new Date(row.created_at), { addSuffix: true })}
                                    </TableCell>
                                    <TableCell>
                                        <div className="flex flex-col">
                                            <span className="font-semibold text-sm capitalize">{row.festival.replace(/_/g, " ")}</span>
                                            <span className="text-[10px] text-muted-foreground uppercase tracking-wider">{row.business_type}</span>
                                        </div>
                                    </TableCell>
                                    <TableCell>
                                        <Badge variant="outline" className="capitalize font-normal text-xs">{row.city}</Badge>
                                    </TableCell>
                                    <TableCell className="text-right">
                                        <span className="font-bold text-emerald-600 dark:text-emerald-400">{row.expected_roi}x</span>
                                    </TableCell>
                                    <TableCell className="text-right">
                                        <div className="flex justify-end gap-2">
                                            <Button
                                                variant="ghost"
                                                size="sm"
                                                className="h-8 w-8 p-0"
                                                onClick={() => setSelectedCampaign(row)}
                                            >
                                                <Eye className="h-4 w-4" />
                                            </Button>
                                            <Button
                                                variant="outline"
                                                size="sm"
                                                className="h-8 w-8 p-0"
                                                onClick={async () => {
                                                    try {
                                                        const blob = await api.getBlob('/pdf/campaigns/report', 'POST', { campaigns: [row] });
                                                        const url = window.URL.createObjectURL(blob);
                                                        const a = document.createElement('a');
                                                        a.href = url;
                                                        a.download = `campaign-${row.id}.pdf`;
                                                        a.click();
                                                        window.URL.revokeObjectURL(url);
                                                    } catch (err) {
                                                        console.error("PDF download failed", err);
                                                    }
                                                }}
                                            >
                                                <Download className="h-4 w-4" />
                                            </Button>
                                        </div>
                                    </TableCell>
                                </TableRow>
                            ))
                        )}
                    </TableBody>
                </Table>
            </div>

            <Sheet open={!!selectedCampaign} onOpenChange={() => setSelectedCampaign(null)}>
                <SheetContent className="sm:max-w-md md:max-w-lg">
                    {selectedCampaign && (
                        <div className="space-y-6 pt-6">
                            <SheetHeader>
                                <div className="flex items-center justify-between">
                                    <Badge className="bg-violet-600">{selectedCampaign.language.toUpperCase()}</Badge>
                                    <span className="text-xs text-muted-foreground">ID: {selectedCampaign.id.slice(0, 8)}</span>
                                </div>
                                <SheetTitle className="text-2xl font-bold capitalize">
                                    {selectedCampaign.festival.replace(/_/g, " ")} Campaign
                                </SheetTitle>
                                <SheetDescription className="flex items-center gap-2">
                                    Created for {selectedCampaign.business_type} in {selectedCampaign.city}
                                </SheetDescription>
                            </SheetHeader>

                            <div className="space-y-4">
                                <div className="grid grid-cols-2 gap-4">
                                    <div className="p-3 bg-emerald-50 dark:bg-emerald-950/20 rounded-lg border border-emerald-100 dark:border-emerald-900">
                                        <p className="text-[10px] uppercase font-bold text-emerald-700 dark:text-emerald-400 mb-1">Cultural Score</p>
                                        <p className="text-2xl font-black text-emerald-600 dark:text-emerald-400">{(selectedCampaign.cultural_score * 100).toFixed(1)}%</p>
                                    </div>
                                    <div className="p-3 bg-blue-50 dark:bg-blue-950/20 rounded-lg border border-blue-100 dark:border-blue-900">
                                        <p className="text-[10px] uppercase font-bold text-blue-700 dark:text-blue-400 mb-1">Expected ROI</p>
                                        <p className="text-2xl font-black text-blue-600 dark:text-blue-400">{selectedCampaign.expected_roi}x</p>
                                    </div>
                                </div>

                                <div className="space-y-2">
                                    <h4 className="text-sm font-bold flex items-center gap-2">
                                        <CheckCircle2 className="h-4 w-4 text-violet-500" />
                                        Campaign Message
                                    </h4>
                                    <ScrollArea className="h-48 w-full rounded-md border p-4 bg-slate-50 dark:bg-zinc-900">
                                        <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                                            &quot;{selectedCampaign.message}&quot;
                                        </p>
                                    </ScrollArea>
                                </div>

                                {/* Budget */}
                                <div className="flex justify-between items-center p-3 bg-muted/50 rounded-lg border border-dashed">
                                    <span className="text-xs font-medium">Campaign Budget</span>
                                    <span className="font-mono font-bold">₹{selectedCampaign.budget.toLocaleString()}</span>
                                </div>
                            </div>
                        </div>
                    )}
                </SheetContent>
            </Sheet>
        </>
    );
}
