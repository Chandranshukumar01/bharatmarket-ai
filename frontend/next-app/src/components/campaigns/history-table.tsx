"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { formatDistanceToNow } from "date-fns";
import { Eye, CheckCircle2, AlertCircle, Loader2, Download } from "lucide-react";

import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow
} from "../../components/ui/table";
import { Badge } from "../../components/ui/badge";
import {
    Card,
    CardContent,
    CardHeader,
    CardTitle
} from "../../components/ui/card";
import {
    Sheet,
    SheetContent,
    SheetDescription,
    SheetHeader,
    SheetTitle,
} from "../../components/ui/sheet";
import { Button } from "../../components/ui/button";
import { Skeleton } from "../../components/ui/skeleton";
import { ScrollArea } from "../../components/ui/scroll-area";

interface CampaignItem {
    id: number;
    created_at: string;
    city: string;
    festival: string;
    business_type: string;
    budget: number;
    language: string;
    message: string;
    cultural_score: number;
    expected_roi: number;
    is_demo_mode?: boolean;
}

export function HistoryTable() {
    const { getToken, isLoaded, isSignedIn } = useAuth();
    const [data, setData] = useState<CampaignItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [selectedCampaign, setSelectedCampaign] = useState<CampaignItem | null>(null);

    useEffect(() => {
        const fetchData = async () => {
            if (!isLoaded || !isSignedIn) {
                setLoading(false);
                return;
            }

            try {
                const token = await getToken();
                const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/history/campaigns`, {
                    headers: { Authorization: `Bearer ${token}` }
                });
                if (response.ok) {
                    const result = await response.json();
                    setData(result.items || []);
                }
            } catch (error) {
                console.error("Failed to fetch history", error);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [isLoaded, isSignedIn, getToken]);

    if (loading) {
        return (
            <div className="space-y-4">
                {[1, 2, 3, 4, 5].map((i) => (
                    <Skeleton key={i} className="h-12 w-full" />
                ))}
            </div>
        );
    }

    return (
        <>
            <Card>
                <CardHeader>
                    <CardTitle>Recent Campaign Runs</CardTitle>
                </CardHeader>
                <CardContent>
                    <Table>
                        <TableHeader>
                            <TableRow>
                                <TableHead>Date</TableHead>
                                <TableHead>Campaign</TableHead>
                                <TableHead>Budget</TableHead>
                                <TableHead>Score</TableHead>
                                <TableHead>ROI</TableHead>
                                <TableHead className="text-right">Actions</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {data.length === 0 ? (
                                <TableRow>
                                    <TableCell colSpan={6} className="text-center py-8 text-muted-foreground">
                                        No campaign history found.
                                    </TableCell>
                                </TableRow>
                            ) : (
                                data.map((row) => (
                                    <TableRow key={row.id}>
                                        <TableCell className="text-xs text-muted-foreground whitespace-nowrap">
                                            {formatDistanceToNow(new Date(row.created_at))} ago
                                        </TableCell>
                                        <TableCell>
                                            <div className="flex flex-col">
                                                <div className="flex items-center gap-2">
                                                    <span className="font-medium capitalize">{row.festival} in {row.city}</span>
                                                    {row.is_demo_mode && (
                                                        <Badge variant="outline" className="text-[10px] border-orange-200 text-orange-600 bg-orange-50 px-1 py-0 h-4">
                                                            DEMO
                                                        </Badge>
                                                    )}
                                                </div>
                                                <div className="flex gap-1 mt-1">
                                                    <Badge variant="secondary" className="text-[10px] px-1 h-5">{row.business_type}</Badge>
                                                    <Badge className="text-[10px] bg-violet-100 text-violet-700 hover:bg-violet-100 border-none px-1 h-5">
                                                        {row.language.toUpperCase()}
                                                    </Badge>
                                                </div>
                                            </div>
                                        </TableCell>
                                        <TableCell>₹{row.budget.toLocaleString()}</TableCell>
                                        <TableCell>
                                            <Badge variant={row.cultural_score > 0.9 ? "default" : "secondary"} className={row.cultural_score > 0.9 ? "bg-emerald-600 hover:bg-emerald-700" : ""}>
                                                {(row.cultural_score * 100).toFixed(0)}%
                                            </Badge>
                                        </TableCell>
                                        <TableCell className="font-bold text-emerald-600">
                                            {row.expected_roi}x
                                        </TableCell>
                                        <TableCell className="text-right flex justify-end gap-2">
                                            <Button
                                                variant="outline"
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
                                                    const token = await getToken();
                                                    const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/pdf/campaigns/report`, {
                                                        method: 'POST',
                                                        headers: {
                                                            'Content-Type': 'application/json',
                                                            'Authorization': `Bearer ${token}`
                                                        },
                                                        body: JSON.stringify({ campaigns: [row] })
                                                    });
                                                    if (response.ok) {
                                                        const blob = await response.blob();
                                                        const url = window.URL.createObjectURL(blob);
                                                        const a = document.createElement('a');
                                                        a.href = url;
                                                        a.download = `campaign-${row.id}.pdf`;
                                                        a.click();
                                                    }
                                                }}
                                            >
                                                <Download className="h-4 w-4" />
                                            </Button>
                                        </TableCell>
                                    </TableRow>
                                ))
                            )}
                        </TableBody>
                    </Table>
                </CardContent>
            </Card>

            <Sheet open={!!selectedCampaign} onOpenChange={(open) => !open && setSelectedCampaign(null)}>
                <SheetContent className="sm:max-w-xl w-full">
                    <SheetHeader className="mb-6">
                        <SheetTitle className="flex items-center gap-2 text-xl">
                            Campaign Details
                            {selectedCampaign?.is_demo_mode && (
                                <Badge variant="outline" className="text-xs border-orange-200 text-orange-600 bg-orange-50">
                                    DEMO
                                </Badge>
                            )}
                        </SheetTitle>
                        <SheetDescription>
                            Generated {selectedCampaign && formatDistanceToNow(new Date(selectedCampaign.created_at))} ago
                        </SheetDescription>
                    </SheetHeader>

                    {selectedCampaign && (
                        <div className="space-y-6">
                            {/* Key Stats Grid */}
                            <div className="grid grid-cols-2 gap-4">
                                <div className="p-4 bg-slate-50 rounded-lg border">
                                    <div className="text-sm text-muted-foreground mb-1">Target Market</div>
                                    <div className="font-semibold capitalize">{selectedCampaign.city}</div>
                                    <div className="text-xs text-muted-foreground capitalize">{selectedCampaign.language}</div>
                                </div>
                                <div className="p-4 bg-slate-50 rounded-lg border">
                                    <div className="text-sm text-muted-foreground mb-1">Focus</div>
                                    <div className="font-semibold capitalize">{selectedCampaign.festival}</div>
                                    <div className="text-xs text-muted-foreground capitalize">{selectedCampaign.business_type}</div>
                                </div>
                            </div>

                            {/* Scores */}
                            <div className="flex gap-4">
                                <div className="flex-1 p-3 bg-emerald-50 border border-emerald-100 rounded-lg flex items-center gap-3">
                                    <div className="h-8 w-8 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-600 font-bold text-sm">
                                        {(selectedCampaign.cultural_score * 100).toFixed(0)}%
                                    </div>
                                    <div>
                                        <div className="text-sm font-medium text-emerald-900">Cultural Score</div>
                                        <div className="text-xs text-emerald-700">Expert Validated</div>
                                    </div>
                                </div>
                                <div className="flex-1 p-3 bg-blue-50 border border-blue-100 rounded-lg flex items-center gap-3">
                                    <div className="h-8 w-8 rounded-full bg-blue-100 flex items-center justify-center text-blue-600 font-bold text-sm">
                                        {selectedCampaign.expected_roi}x
                                    </div>
                                    <div>
                                        <div className="text-sm font-medium text-blue-900">Expected ROI</div>
                                        <div className="text-xs text-blue-700">Projected Return</div>
                                    </div>
                                </div>
                            </div>

                            {/* Generated Content */}
                            <div>
                                <h4 className="text-sm font-medium mb-3 flex items-center gap-2">
                                    <CheckCircle2 className="h-4 w-4 text-green-600" />
                                    Generated Content
                                </h4>
                                <ScrollArea className="h-[200px] w-full rounded-md border p-4 bg-white">
                                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                                        "{selectedCampaign.message}"
                                    </p>
                                </ScrollArea>
                            </div>

                            {/* Budget */}
                            <div className="pt-4 border-t">
                                <div className="flex justify-between items-center">
                                    <span className="text-sm font-medium text-muted-foreground">Total Budget</span>
                                    <span className="text-lg font-bold">₹{selectedCampaign.budget.toLocaleString()}</span>
                                </div>
                            </div>
                        </div>
                    )}
                </SheetContent>
            </Sheet>
        </>
    );
}
