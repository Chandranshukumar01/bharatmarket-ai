"use client";

import { useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "src/components/ui/card";
import { Button } from "src/components/ui/button";
import { Textarea } from "src/components/ui/textarea";
import { Label } from "src/components/ui/label";
import {
    Search,
    ShieldCheck,
    TrendingUp,
    AlertTriangle,
    CheckCircle2,
    Loader2,
    BarChart,
    Target
} from "lucide-react";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue
} from "src/components/ui/select";
import { Progress } from "src/components/ui/progress";
import { Badge } from "src/components/ui/badge";

import { useApiClient, API_ENDPOINTS } from "src/lib/api-client";

interface EvaluationResults {
    cultural_safety: {
        score: number;
        insights: string[];
        flags: string[];
    };
    expert_similarity: number;
    similarity_score?: number;
    warnings?: string[];
}

interface PredictionRecommendations {
    send_time?: string;
    days_before?: number;
    action?: string;
}

interface PredictionResults {
    predicted_roi: number;
    roi_range: [number, number];
    confidence: number;
    open_rate: number;
    conversion_rate: number;
    recommendations: PredictionRecommendations;
}

export default function EvaluationPage() {
    const { isSignedIn } = useAuth();
    const [loading, setLoading] = useState(false);
    const [results, setResults] = useState<EvaluationResults | null>(null);
    const [prediction, setPrediction] = useState<PredictionResults | null>(null);
    const api = useApiClient();

    // Form state
    const [text, setText] = useState("");
    const [city, setCity] = useState("mumbai");
    const [festival, setFestival] = useState("diwali");
    const [businessType] = useState("retail");
    const [language] = useState("english");

    const handleEvaluate = async () => {
        if (!text || !isSignedIn) return;
        setLoading(true);
        try {
            // 1. Compare with experts
            const compareData = await api.post<EvaluationResults>(API_ENDPOINTS.evaluation.compare, {
                text, city, festival, business_type: businessType, language
            });
            setResults(compareData);

            // 2. Predict performance
            const predictData = await api.post<PredictionResults>(API_ENDPOINTS.evaluation.predict, {
                city,
                festival,
                business_type: businessType,
                budget: 10000,
                tone: "balanced"
            });
            setPrediction(predictData);

        } catch (error) {
            console.error("Evaluation failed:", error);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="p-8 max-w-6xl mx-auto">
            <div className="mb-8">
                <h2 className="text-3xl font-bold">AI Evaluation Engine</h2>
                <p className="text-muted-foreground">Audit your campaign copy for cultural safety and predict performance</p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                {/* Input Panel */}
                <div className="lg:col-span-1 space-y-6">
                    <Card>
                        <CardHeader>
                            <CardTitle className="text-lg">Campaign Audit</CardTitle>
                            <CardDescription>Input your campaign details for analysis</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            <div className="grid gap-2">
                                <Label>Target City</Label>
                                <Select value={city} onValueChange={setCity}>
                                    <SelectTrigger>
                                        <SelectValue />
                                    </SelectTrigger>
                                    <SelectContent>
                                        <SelectItem value="mumbai">Mumbai</SelectItem>
                                        <SelectItem value="jaipur">Jaipur</SelectItem>
                                        <SelectItem value="lucknow">Lucknow</SelectItem>
                                        <SelectItem value="surat">Surat</SelectItem>
                                    </SelectContent>
                                </Select>
                            </div>
                            <div className="grid gap-2">
                                <Label>Festival</Label>
                                <Select value={festival} onValueChange={setFestival}>
                                    <SelectTrigger>
                                        <SelectValue />
                                    </SelectTrigger>
                                    <SelectContent>
                                        <SelectItem value="diwali">Diwali</SelectItem>
                                        <SelectItem value="navratri">Navratri</SelectItem>
                                        <SelectItem value="ganesh_chaturthi">Ganesh Chaturthi</SelectItem>
                                        <SelectItem value="holi">Holi</SelectItem>
                                    </SelectContent>
                                </Select>
                            </div>
                            <div className="grid gap-2">
                                <Label>Campaign Text</Label>
                                <Textarea
                                    placeholder="Paste your marketing message here..."
                                    className="min-h-[150px]"
                                    value={text}
                                    onChange={(e) => setText(e.target.value)}
                                />
                            </div>
                            <Button
                                className="w-full"
                                onClick={handleEvaluate}
                                disabled={loading || !text}
                            >
                                {loading ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Search className="h-4 w-4 mr-2" />}
                                {loading ? "Analyzing..." : "Run Evaluation"}
                            </Button>
                        </CardContent>
                    </Card>
                </div>

                {/* Results Panel */}
                <div className="lg:col-span-2 space-y-6">
                    {!results && !loading && (
                        <div className="h-full flex flex-col items-center justify-center text-muted-foreground border-2 border-dashed rounded-xl p-12">
                            <Target className="h-12 w-12 mb-4 opacity-20" />
                            <p>Ready for evaluation. Enter campaign details to start.</p>
                        </div>
                    )}

                    {loading && (
                        <div className="space-y-6">
                            <Card className="animate-pulse">
                                <CardContent className="h-48" />
                            </Card>
                            <Card className="animate-pulse">
                                <CardContent className="h-48" />
                            </Card>
                        </div>
                    )}

                    {results && !loading && (
                        <>
                            {/* Cultural Safety Card */}
                            <Card className="border-l-4 border-l-emerald-500">
                                <CardHeader className="pb-2">
                                    <div className="flex justify-between items-center">
                                        <CardTitle className="text-lg flex items-center gap-2">
                                            <ShieldCheck className="h-5 w-5 text-emerald-500" />
                                            Cultural Integrity Audit
                                        </CardTitle>
                                        <Badge variant="outline" className="bg-emerald-50 text-emerald-700 border-emerald-200">
                                            {(results.cultural_safety?.score || 0) * 100}% Safe
                                        </Badge>
                                    </div>
                                </CardHeader>
                                <CardContent>
                                    <div className="space-y-4">
                                        <Progress value={(results.cultural_safety?.score || 0) * 100} className="h-2" />

                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
                                            <div className="space-y-2">
                                                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Analysis Results</h4>
                                                <ul className="space-y-1.5">
                                                    {(results.cultural_safety?.insights || []).map((insight: string, i: number) => (
                                                        <li key={i} className="text-sm flex items-start gap-2">
                                                            <CheckCircle2 className="h-4 w-4 text-emerald-500 mt-0.5 shrink-0" />
                                                            <span>{insight}</span>
                                                        </li>
                                                    ))}
                                                </ul>
                                            </div>
                                            <div className="space-y-2">
                                                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Risk Assessment</h4>
                                                {results.cultural_safety?.flags?.length > 0 ? (
                                                    <ul className="space-y-1.5">
                                                        {results.cultural_safety?.flags?.map((flag: string, i: number) => (
                                                            <li key={i} className="text-sm flex items-start gap-2 text-amber-600">
                                                                <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />
                                                                <span>{flag}</span>
                                                            </li>
                                                        ))}
                                                    </ul>
                                                ) : (
                                                    <p className="text-sm text-emerald-600 italic">No cultural risks detected.</p>
                                                )}
                                            </div>
                                        </div>
                                    </div>
                                </CardContent>
                            </Card>

                            {/* Predictive Performance Card */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <Card className="border-l-4 border-l-blue-500">
                                    <CardHeader className="pb-2">
                                        <CardTitle className="text-lg flex items-center gap-2">
                                            <TrendingUp className="h-5 w-5 text-blue-500" />
                                            Predictive ROI
                                        </CardTitle>
                                    </CardHeader>
                                    <CardContent>
                                        <div className="text-3xl font-bold text-blue-600">
                                            {prediction?.predicted_roi || "0.0"}x
                                        </div>
                                        <p className="text-xs text-muted-foreground mt-1">
                                            Estimated range: {prediction?.roi_range?.[0] || 0}x - {prediction?.roi_range?.[1] || 0}x
                                        </p>
                                        <div className="mt-4 flex items-center gap-2">
                                            <div className="text-xs font-medium">Confidence</div>
                                            <Progress value={(prediction?.confidence || 0) * 100} className="h-1.5 flex-1" />
                                            <div className="text-xs font-bold">{((prediction?.confidence || 0) * 100).toFixed(0)}%</div>
                                        </div>
                                    </CardContent>
                                </Card>

                                <Card className="border-l-4 border-l-violet-500">
                                    <CardHeader className="pb-2">
                                        <CardTitle className="text-lg flex items-center gap-2">
                                            <BarChart className="h-5 w-5 text-violet-500" />
                                            Market Benchmark
                                        </CardTitle>
                                    </CardHeader>
                                    <CardContent>
                                        <div className="space-y-3">
                                            <div className="flex justify-between items-center">
                                                <span className="text-sm text-muted-foreground">Expert Similarity</span>
                                                <span className="text-sm font-bold">{((results?.similarity_score || 0) * 100).toFixed(1)}%</span>
                                            </div>
                                            <div className="flex justify-between items-center">
                                                <span className="text-sm text-muted-foreground">Expected Open Rate</span>
                                                <span className="text-sm font-bold">{((prediction?.open_rate || 0) * 100).toFixed(1)}%</span>
                                            </div>
                                            <div className="flex justify-between items-center">
                                                <span className="text-sm text-muted-foreground">Conv. Rate</span>
                                                <span className="text-sm font-bold">{((prediction?.conversion_rate || 0) * 100).toFixed(1)}%</span>
                                            </div>
                                        </div>
                                    </CardContent>
                                </Card>
                            </div>

                            {/* Recommendations Card */}
                            <Card>
                                <CardHeader>
                                    <CardTitle className="text-lg">Optimization Recommendations</CardTitle>
                                </CardHeader>
                                <CardContent>
                                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                                        <div className="p-3 bg-muted rounded-lg">
                                            <p className="text-[10px] uppercase font-bold text-muted-foreground mb-1">Optimal Send Time</p>
                                            <p className="text-sm font-semibold">{prediction?.recommendations?.send_time || "N/A"}</p>
                                        </div>
                                        <div className="p-3 bg-muted rounded-lg">
                                            <p className="text-[10px] uppercase font-bold text-muted-foreground mb-1">Lead Time</p>
                                            <p className="text-sm font-semibold">{prediction?.recommendations?.days_before || "N/A"} days before festival</p>
                                        </div>
                                        <div className="p-3 bg-muted rounded-lg">
                                            <p className="text-[10px] uppercase font-bold text-muted-foreground mb-1">Strategy</p>
                                            <p className="text-sm font-semibold">{prediction?.recommendations?.action || "N/A"}</p>
                                        </div>
                                    </div>

                                    {results?.warnings && results.warnings.length > 0 && (
                                        <div className="mt-4 p-3 bg-amber-50 border border-amber-200 rounded-lg">
                                            <p className="text-xs font-semibold text-amber-800 flex items-center gap-1">
                                                <AlertTriangle className="h-3 w-3" />
                                                Suggestions for Improvement
                                            </p>
                                            <ul className="mt-1 list-disc list-inside text-[11px] text-amber-700">
                                                {results.warnings.map((warning: string, i: number) => (
                                                    <li key={i}>{warning}</li>
                                                ))}
                                            </ul>
                                        </div>
                                    )}
                                </CardContent>
                            </Card>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
