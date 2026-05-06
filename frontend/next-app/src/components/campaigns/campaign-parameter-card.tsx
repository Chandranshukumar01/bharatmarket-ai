"use client";

import { UseFormReturn } from "react-hook-form";
import { Sparkles, TrendingUp, Send, Loader2 } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "../ui/form";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../ui/select";
import { Input } from "../ui/input";
import { Checkbox } from "../ui/checkbox";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";

interface Option {
    label: string;
    value: string;
}

interface CampaignParameterCardProps {
    form: UseFormReturn<{
        city: string;
        festival: string;
        business_type: string;
        budget: number;
        optimize_revenue: boolean;
        tone: string;
        languages: string[];
    }>;
    onSubmit: (values: {
        city: string;
        festival: string;
        business_type: string;
        budget: number;
        optimize_revenue: boolean;
        tone: string;
        languages: string[];
    }) => void;
    loading: boolean;
    festivalOptions: Option[];
    businessTypeOptions: Option[];
    languagesOptions: Option[];
    toneOptions: Option[];
}

export function CampaignParameterCard({
    form,
    onSubmit,
    loading,
    festivalOptions,
    businessTypeOptions,
    languagesOptions,
    toneOptions
}: CampaignParameterCardProps) {
    return (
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
                                        <Input type="number" {...field} />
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
                                                form.setValue("languages", current.filter((l: string) => l !== lang.value));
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
    );
}
