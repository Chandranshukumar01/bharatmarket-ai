"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useAuth } from "@clerk/nextjs";
import * as z from "zod";
import {
    Loader2,
    Send,
    Sparkles,
    CheckCircle2,
    AlertCircle
} from "lucide-react";

import { Button } from "../../components/ui/button";
import {
    Form,
    FormControl,
    FormField,
    FormItem,
    FormLabel,
    FormMessage,
} from "../../components/ui/form";
import { Input } from "../../components/ui/input";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue
} from "../../components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card";
import { Badge } from "../../components/ui/badge";
import { ScrollArea } from "../../components/ui/scroll-area";
import { Checkbox } from "../../components/ui/checkbox";
import { TrendingUp, Clock, Zap } from "lucide-react";

const formSchema = z.object({
    city: z.string().min(2, { message: "City is required" }),
    festival: z.string().min(2, { message: "Festival is required" }),
    business_type: z.string().min(2, { message: "Business type is required" }),
    budget: z.coerce.number().positive({ message: "Budget must be positive" }),
    languages: z.array(z.string()).min(1, { message: "Select at least one language" }),
    tone: z.string().min(1, { message: "Select a campaign tone" }),
    optimize_revenue: z.boolean().default(true),
});

const languagesOptions = [
    { label: "English", value: "english" },
    { label: "Hindi", value: "hindi" },
    { label: "Gujarati", value: "gujarati" },
    { label: "Tamil", value: "tamil" },
];

const festivalOptions = [
    { label: "Diwali", value: "diwali" }, // Rating: 5
    { label: "Navratri", value: "navratri" }, // Rating: 5
    { label: "Dhanteras", value: "dhanteras" }, // Rating: 5
    { label: "Eid ul-Fitr", value: "eid_ul_fitr" }, // Rating: 4
    { label: "Teej", value: "teej" }, // Rating: 4
    { label: "Uttarayan / Makar Sankranti", value: "uttarayan" }, // Rating: 4
    { label: "Ganesh Chaturthi", value: "ganesh_chaturthi" }, // Rating: 4
    { label: "Janmashtami", value: "janmashtami" }, // Rating: 3
    { label: "Holi", value: "holi" }, // Rating: 3
    { label: "Raksha Bandhan", value: "raksha_bandhan" }, // Rating: 3
    { label: "Onam", value: "onam" }, // Rating: 3
    { label: "Karwa Chauth", value: "karwa_chauth" }, // Rating: 4
    { label: "Baisakhi", value: "baisakhi" }, // Rating: 3
    { label: "Eid al-Adha", value: "eid_al_adha" }, // Rating: 4
    { label: "Christmas", value: "christmas" }, // Rating: 4
];

const toneOptions = [
    { label: "Balanced", value: "balanced" },
    { label: "Traditional", value: "traditional" },
    { label: "Modern", value: "modern" },
    { label: "Urgent", value: "urgent" },
];

const businessTypeOptions = [
    { label: "Jewelry", value: "jewelry" },
    { label: "Textiles", value: "textiles" },
    { label: "Electronics", value: "electronics" },
    { label: "Retail", value: "retail" },
    { label: "Food & Sweets", value: "food" },
    { label: "Fashion", value: "fashion" },
    { label: "Decor & Gifts", value: "decor" }, // Inferred from festival needs
];

export function GeneratorForm() {
    const [loading, setLoading] = useState(false);
    const [results, setResults] = useState<any[]>([]);
    const [error, setError] = useState<string | null>(null);
    const { getToken } = useAuth();

    const form = useForm({
        resolver: zodResolver(formSchema),
        defaultValues: {
            city: "mumbai",
            festival: "diwali",
            business_type: "retail",
            budget: 5000,
            languages: ["english"],
            tone: "balanced",
            optimize_revenue: true,
        },
    });

    async function onSubmit(values: z.infer<typeof formSchema>) {
        setLoading(true);
        setResults([]);
        setError(null);

        try {
            const token = await getToken();
            const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/campaigns/generate/stream`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${token}`
                },
                body: JSON.stringify(values),
            });

            if (!response.ok) throw new Error("Failed to start generation");

            const reader = response.body?.getReader();
            const decoder = new TextDecoder();

            if (!reader) return;

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                const chunk = decoder.decode(value, { stream: true });
                const lines = chunk.split("\n");

                for (const line of lines) {
                    if (line.startsWith("data: ")) {
                        try {
                            const data = JSON.parse(line.slice(6));
                            // Only add if there's actual content (filter out empty "done" events)
                            if (data.language) {
                                setResults((prev) => [...prev, data]);
                            }
                        } catch (e) {
                            console.error("Error parsing stream chunk", e);
                        }
                    }
                }
            }
        } catch (err: any) {
            setError(err.message || "An unexpected error occurred");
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
                </CardHeader>
                <CardContent>
                    <Form {...form}>
                        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
                            <FormField
                                control={form.control}
                                name="city"
                                render={({ field }) => (
                                    <FormItem>
                                        <FormLabel>City</FormLabel>
                                        <Select onValueChange={field.onChange} defaultValue={field.value}>
                                            <FormControl>
                                                <SelectTrigger>
                                                    <SelectValue placeholder="Select a city" />
                                                </SelectTrigger>
                                            </FormControl>
                                            <SelectContent>
                                                <SelectItem value="mumbai">Mumbai</SelectItem>
                                                <SelectItem value="jaipur">Jaipur</SelectItem>
                                                <SelectItem value="lucknow">Lucknow</SelectItem>
                                                <SelectItem value="surat">Surat</SelectItem>
                                            </SelectContent>
                                        </Select>
                                        <FormMessage />
                                    </FormItem>
                                )}
                            />
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                                <FormField
                                    control={form.control}
                                    name="festival"
                                    render={({ field }) => (
                                        <FormItem>
                                            <FormLabel>Festival</FormLabel>
                                            <Select onValueChange={field.onChange} defaultValue={field.value}>
                                                <FormControl>
                                                    <SelectTrigger>
                                                        <SelectValue placeholder="Select a festival" />
                                                    </SelectTrigger>
                                                </FormControl>
                                                <SelectContent>
                                                    {festivalOptions.map((festival) => (
                                                        <SelectItem key={festival.value} value={festival.value}>
                                                            {festival.label}
                                                        </SelectItem>
                                                    ))}
                                                </SelectContent>
                                            </Select>
                                            <FormMessage />
                                        </FormItem>
                                    )}
                                />
                                <FormField
                                    control={form.control}
                                    name="business_type"
                                    render={({ field }) => (
                                        <FormItem>
                                            <FormLabel>Business Type</FormLabel>
                                            <Select onValueChange={field.onChange} defaultValue={field.value}>
                                                <FormControl>
                                                    <SelectTrigger>
                                                        <SelectValue placeholder="Select a business type" />
                                                    </SelectTrigger>
                                                </FormControl>
                                                <SelectContent>
                                                    {businessTypeOptions.map((type) => (
                                                        <SelectItem key={type.value} value={type.value}>
                                                            {type.label}
                                                        </SelectItem>
                                                    ))}
                                                </SelectContent>
                                            </Select>
                                            <FormMessage />
                                        </FormItem>
                                    )}
                                />
                            </div>
                            <FormField
                                control={form.control}
                                name="budget"
                                render={({ field }) => (
                                    <FormItem>
                                        <FormLabel>Budget (INR)</FormLabel>
                                        <FormControl>
                                            <Input type="number" {...field} value={field.value as any} />
                                        </FormControl>
                                        <FormMessage />
                                    </FormItem>
                                )}
                            />

                            <FormField
                                control={form.control}
                                name="optimize_revenue"
                                render={({ field }) => (
                                    <FormItem className="flex flex-row items-start space-x-3 space-y-0 rounded-md border p-4 bg-violet-50/50 dark:bg-violet-950/10 border-violet-200 dark:border-violet-900">
                                        <FormControl>
                                            <Checkbox
                                                checked={field.value}
                                                onCheckedChange={field.onChange}
                                            />
                                        </FormControl>
                                        <div className="space-y-1 leading-none">
                                            <FormLabel className="text-violet-700 dark:text-violet-400 font-semibold flex items-center gap-2">
                                                <TrendingUp className="h-4 w-4" />
                                                Revenue Optimization Engine
                                            </FormLabel>
                                            <p className="text-[11px] text-muted-foreground">
                                                Auto-adjust pricing & send-time for maximum ROI.
                                            </p>
                                        </div>
                                    </FormItem>
                                )}
                            />

                            <FormField
                                control={form.control}
                                name="tone"
                                render={({ field }) => (
                                    <FormItem>
                                        <FormLabel>Campaign Tone</FormLabel>
                                        <Select onValueChange={field.onChange} defaultValue={field.value}>
                                            <FormControl>
                                                <SelectTrigger>
                                                    <SelectValue placeholder="Select a tone" />
                                                </SelectTrigger>
                                            </FormControl>
                                            <SelectContent>
                                                {toneOptions.map((tone) => (
                                                    <SelectItem key={tone.value} value={tone.value}>
                                                        {tone.label}
                                                    </SelectItem>
                                                ))}
                                            </SelectContent>
                                        </Select>
                                        <FormMessage />
                                    </FormItem>
                                )}
                            />

                            <div className="space-y-2">
                                <FormLabel>Target Languages</FormLabel>
                                <div className="flex flex-wrap gap-2">
                                    {languagesOptions.map((lang) => (
                                        <Badge
                                            key={lang.value}
                                            variant={form.watch("languages").includes(lang.value) ? "default" : "outline"}
                                            className="cursor-pointer px-3 py-1"
                                            onClick={() => {
                                                const current = form.getValues("languages");
                                                if (current.includes(lang.value)) {
                                                    form.setValue("languages", current.filter(l => l !== lang.value));
                                                } else {
                                                    form.setValue("languages", [...current, lang.value]);
                                                }
                                            }}
                                        >
                                            {lang.label}
                                        </Badge>
                                    ))}
                                </div>
                            </div>

                            <Button type="submit" className="w-full" disabled={loading}>
                                {loading ? (
                                    <>
                                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                                        Generating...
                                    </>
                                ) : (
                                    <>
                                        <Send className="mr-2 h-4 w-4" />
                                        Generate Campaign
                                    </>
                                )}
                            </Button>
                        </form>
                    </Form>
                </CardContent>
            </Card>

            <div className="space-y-6">
                <h3 className="text-xl font-semibold flex items-center gap-2">
                    Results
                    {loading && <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />}
                </h3>

                {error && (
                    <div className="bg-destructive/10 border border-destructive/20 text-destructive p-4 rounded-lg flex items-center gap-3">
                        <AlertCircle className="h-5 w-5" />
                        <p>{error}</p>
                    </div>
                )}

                <ScrollArea className="h-[600px] pr-4">
                    <div className="space-y-4">
                        {results.length === 0 && !loading && !error && (
                            <div className="h-[400px] border-2 border-dashed rounded-lg flex flex-col items-center justify-center text-muted-foreground">
                                <Sparkles className="h-10 w-10 mb-4 opacity-20" />
                                <p>Generated campaigns will appear here</p>
                            </div>
                        )}

                        {results.map((res, i) => (
                            <Card key={i} className="border-l-4 border-l-violet-500 overflow-hidden animate-in fade-in slide-in-from-right-4 duration-500">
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
                                        "{res.data?.message || res.error || "No message"}"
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

                                    {res.status === "success" && res.data?.validation?.insights?.length > 0 && (
                                        <div className="mt-4 space-y-1">
                                            <span className="text-xs font-semibold text-muted-foreground">Cultural Insights:</span>
                                            <ul className="text-[11px] space-y-0.5 list-disc list-inside text-muted-foreground">
                                                {res.data.validation.insights.map((insight: string, idx: number) => (
                                                    <li key={idx}>{insight}</li>
                                                ))}
                                            </ul>
                                        </div>
                                    )}

                                    {res.status === "success" && form.getValues("optimize_revenue") && (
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
                                                "Optimized for Price Sensitive segment. Suggested free shipping over 20% discount to protect margins."
                                            </p>
                                        </div>
                                    )}
                                </CardContent>
                            </Card>
                        ))}

                        {loading && (
                            <Card className="border-dashed animate-pulse">
                                <CardContent className="h-32 flex items-center justify-center text-muted-foreground">
                                    Generating next language...
                                </CardContent>
                            </Card>
                        )}
                    </div>
                </ScrollArea>
            </div>
        </div>
    );
}

