"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useAuth } from "@clerk/nextjs";
import { createParser } from "eventsource-parser";
import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    CardDescription
} from "../../components/ui/card";
import { Button } from "../../components/ui/button";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "../../components/ui/form";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../../components/ui/select";
import { Slider } from "../../components/ui/slider";
import { ScrollArea } from "../../components/ui/scroll-area";
import { Badge } from "../../components/ui/badge";
import { Loader2, Sparkles } from "lucide-react";
import { CampaignResultCard } from "./campaign-result-card";
import { useApiClient, API_ENDPOINTS } from "../../lib/api-client";
import { CampaignGenerationRequest, CampaignGenerationRequestSchema } from "../../lib/api-contract";

const languagesOptions = [
    { label: "English", value: "english" },
    { label: "Hindi", value: "hindi" },
    { label: "Gujarati", value: "gujarati" },
    { label: "Tamil", value: "tamil" },
    { label: "Telugu", value: "telugu" },
    { label: "Marathi", value: "marathi" },
    { label: "Bengali", value: "bengali" },
    { label: "Kannada", value: "kannada" },
    { label: "Malayalam", value: "malayalam" },
    { label: "Punjabi", value: "punjabi" },
];

interface StreamResult {
    status: string;
    language: string;
    data: {
        message: string;
        cultural_score: number;
        expected_roi: number;
        validation?: {
            insights?: string[];
        };
    };
}

export function GeneratorForm() {
    const { isSignedIn } = useAuth();
    const [loading, setLoading] = useState(false);
    const [results, setResults] = useState<StreamResult[]>([]);
    const [currentStreamingText, setCurrentStreamingText] = useState("");
    const [error, setError] = useState<string | null>(null);
    const api = useApiClient();

    const form = useForm<CampaignGenerationRequest>({
        resolver: zodResolver(CampaignGenerationRequestSchema),
        defaultValues: {
            business_type: "jewelry",
            city: "mumbai",
            languages: ["hindi"],
            festival: "diwali",
            budget: 5000,
            tone: "balanced",
            optimize_revenue: true
        },
    });

    async function onSubmit(values: CampaignGenerationRequest) {
        if (!isSignedIn) {
            setError("Please sign in to generate campaigns.");
            return;
        }
        setLoading(true);
        setResults([]);
        setCurrentStreamingText("");
        setError(null);

        try {
            console.log("[Generate] Submitting campaign request:", values);
            const response = await api.stream(API_ENDPOINTS.campaigns.generateStream, values);
            console.log("[Generate] Stream response received, status:", response.status);
            const reader = response.body?.getReader();
            if (!reader) {
                setError("No response body received from server.");
                return;
            }

            const parser = createParser({
                onEvent: (event) => {
                    try {
                        const data = JSON.parse(event.data);
                        if (data.type === "token") {
                            setCurrentStreamingText((prev) => prev + data.content);
                        } else if (data.type === "complete") {
                            setResults((prev) => [...prev, data.result]);
                            setCurrentStreamingText("");
                        } else if (data.type === "error") {
                            setError(data.message || "Generation failed on the server.");
                        }
                    } catch (e) {
                        console.error("Parse error", e);
                    }
                }
            });

            const decoder = new TextDecoder();
            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                parser.feed(decoder.decode(value));
            }

        } catch (err) {
            const message = err instanceof Error ? err.message : "An unexpected error occurred.";
            console.error("[Generate] Generation failed:", message, err);
            setError(message);
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <Card>
                <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                        <Sparkles className="h-5 w-5 text-violet-500" />
                        Campaign Parameters
                    </CardTitle>
                    <CardDescription>AI-driven cultural intelligence for Tier 2 & 3 markets</CardDescription>
                </CardHeader>
                <CardContent>
                    <Form {...form}>
                        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
                            <div className="grid grid-cols-2 gap-4">
                                <FormField
                                    control={form.control}
                                    name="business_type"
                                    render={({ field }) => (
                                        <FormItem>
                                            <FormLabel>Business Type</FormLabel>
                                            <Select onValueChange={field.onChange} defaultValue={field.value}>
                                                <FormControl>
                                                    <SelectTrigger>
                                                        <SelectValue placeholder="Select type" />
                                                    </SelectTrigger>
                                                </FormControl>
                                                <SelectContent>
                                                    <SelectItem value="jewelry">Jewelry</SelectItem>
                                                    <SelectItem value="fashion">Fashion</SelectItem>
                                                    <SelectItem value="electronics">Electronics</SelectItem>
                                                    <SelectItem value="food">Food & Beverage</SelectItem>
                                                </SelectContent>
                                            </Select>
                                            <FormMessage />
                                        </FormItem>
                                    )}
                                />
                                <FormField
                                    control={form.control}
                                    name="city"
                                    render={({ field }) => (
                                        <FormItem>
                                            <FormLabel>Target City</FormLabel>
                                            <Select onValueChange={field.onChange} defaultValue={field.value}>
                                                <FormControl>
                                                    <SelectTrigger>
                                                        <SelectValue placeholder="Select city" />
                                                    </SelectTrigger>
                                                </FormControl>
                                                <SelectContent>
                                                    <SelectItem value="mumbai">Mumbai</SelectItem>
                                                    <SelectItem value="jaipur">Jaipur</SelectItem>
                                                    <SelectItem value="surat">Surat</SelectItem>
                                                    <SelectItem value="lucknow">Lucknow</SelectItem>
                                                </SelectContent>
                                            </Select>
                                            <FormMessage />
                                        </FormItem>
                                    )}
                                />
                            </div>

                            <FormField
                                control={form.control}
                                name="languages"
                                render={({ field }) => (
                                    <FormItem>
                                        <FormLabel>Primary Language</FormLabel>
                                        <Select
                                            onValueChange={(val) => field.onChange([val])}
                                            defaultValue={field.value?.[0]}
                                        >
                                            <FormControl>
                                                <SelectTrigger>
                                                    <SelectValue placeholder="Select language" />
                                                </SelectTrigger>
                                            </FormControl>
                                            <SelectContent>
                                                {languagesOptions.map(opt => (
                                                    <SelectItem key={opt.value} value={opt.value}>{opt.label}</SelectItem>
                                                ))}
                                            </SelectContent>
                                        </Select>
                                        <FormMessage />
                                    </FormItem>
                                )}
                            />

                            <FormField
                                control={form.control}
                                name="budget"
                                render={({ field }) => (
                                    <FormItem>
                                        <div className="flex justify-between items-center mb-4">
                                            <FormLabel>Campaign Budget (INR)</FormLabel>
                                            <span className="font-bold text-violet-600">₹{field.value.toLocaleString()}</span>
                                        </div>
                                        <FormControl>
                                            <Slider
                                                min={1000}
                                                max={50000}
                                                step={500}
                                                defaultValue={[field.value]}
                                                onValueChange={(vals) => field.onChange(vals[0])}
                                            />
                                        </FormControl>
                                        <FormMessage />
                                    </FormItem>
                                )}
                            />

                            <Button type="submit" className="w-full bg-violet-600 hover:bg-violet-700" disabled={loading}>
                                {loading ? (
                                    <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Orchestrating AI Agent...</>
                                ) : (
                                    <><Sparkles className="mr-2 h-4 w-4" /> Generate Cultural Campaign</>
                                )}
                            </Button>
                        </form>
                    </Form>
                    {error && (
                        <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
                            <p className="font-semibold">Generation Error</p>
                            <p className="mt-1">{error}</p>
                        </div>
                    )}
                </CardContent>
            </Card>

            <div className="space-y-6">
                <h3 className="text-xl font-bold flex items-center gap-2 px-1">
                    Generated Intelligence
                    {loading && <Badge variant="secondary" className="animate-pulse">Agent Processing</Badge>}
                </h3>

                <ScrollArea className="h-[500px] pr-4">
                    <div className="space-y-4">
                        {results.length === 0 && !currentStreamingText && (
                            <div className="h-[400px] border-2 border-dashed rounded-xl flex flex-col items-center justify-center text-muted-foreground p-8 text-center">
                                <Sparkles className="h-12 w-12 mb-4 opacity-20" />
                                <p className="font-medium">No campaign generated yet.</p>
                                <p className="text-sm">Configure parameters and hit generate to see the AI agent in action.</p>
                            </div>
                        )}

                        {results.map((res, i) => (
                            <CampaignResultCard
                                key={i}
                                res={res}
                                optimizeRevenue={form.getValues("optimize_revenue")}
                            />
                        ))}

                        {currentStreamingText && (
                            <Card className="border-dashed border-violet-300 bg-violet-50/30 animate-pulse">
                                <CardContent className="pt-6">
                                    <p className="whitespace-pre-wrap text-sm italic text-muted-foreground">
                                        {currentStreamingText}
                                        <span className="inline-block w-2 h-4 ml-1 bg-violet-400 animate-bounce" />
                                    </p>
                                    <div className="mt-4 flex items-center gap-2 text-[10px] text-violet-500 font-bold uppercase tracking-wider">
                                        <Loader2 className="h-3 w-3 animate-spin" />
                                        Streaming from Cultural LLM...
                                    </div>
                                </CardContent>
                            </Card>
                        )}

                        {loading && !currentStreamingText && results.length > 0 && (
                            <Card className="border-dashed">
                                <CardContent className="h-24 flex items-center justify-center text-sm text-muted-foreground italic">
                                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                                    Agent generating next language...
                                </CardContent>
                            </Card>
                        )}
                    </div>
                </ScrollArea>
            </div>
        </div>
    );
}
