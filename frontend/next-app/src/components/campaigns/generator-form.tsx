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

import { ScrollArea } from "../../components/ui/scroll-area";
import { Card, CardContent } from "../../components/ui/card";
import { CampaignResultCard } from "./campaign-result-card";
import { CampaignParameterCard } from "./campaign-parameter-card";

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
            <CampaignParameterCard
                form={form}
                onSubmit={onSubmit}
                loading={loading}
                festivalOptions={festivalOptions}
                businessTypeOptions={businessTypeOptions}
                languagesOptions={languagesOptions}
                toneOptions={toneOptions}
            />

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
                            <CampaignResultCard
                                key={i}
                                res={res}
                                optimizeRevenue={form.getValues("optimize_revenue") ?? false}
                            />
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

