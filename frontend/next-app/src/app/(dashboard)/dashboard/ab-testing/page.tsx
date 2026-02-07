"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../../../components/ui/card";
import { Badge } from "../../../../components/ui/badge";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";
import { ArrowUpRight, CheckCircle2, FlaskConical, Users } from "lucide-react";

const abData = [
    {
        name: "Cultural Accuracy",
        "BharatMarket AI": 94,
        "Generic LLM": 58,
        "Human Junior": 82
    },
    {
        name: "Engagement Rate",
        "BharatMarket AI": 8.5,
        "Generic LLM": 4.2,
        "Human Junior": 6.1
    },
    {
        name: "Conversion ROI",
        "BharatMarket AI": 4.2,
        "Generic LLM": 1.5,
        "Human Junior": 2.8
    }
];

export default function ABTestingPage() {
    return (
        <div className="p-8 space-y-8">
            <div className="flex justify-between items-start">
                <div>
                    <h2 className="text-3xl font-bold flex items-center gap-3">
                        <FlaskConical className="h-8 w-8 text-violet-500" />
                        A/B Testing Experiments
                    </h2>
                    <p className="text-muted-foreground mt-2">
                        Live comparison of BharatMarket AI against baseline models and human control groups.
                    </p>
                </div>
                <Badge variant="outline" className="text-emerald-600 border-emerald-200 bg-emerald-50 px-4 py-1">
                    <CheckCircle2 className="w-4 h-4 mr-2" />
                    Experiment Active
                </Badge>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Expert Match Rate</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-4xl font-bold text-emerald-600">94%</div>
                        <p className="text-xs text-muted-foreground mt-1">
                            <span className="text-emerald-600 font-medium flex items-center">
                                <ArrowUpRight className="h-3 w-3 mr-1" />
                                +36% vs Generic LLM
                            </span>
                        </p>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Traffic Allocation</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-4xl font-bold text-blue-600">50/50</div>
                        <div className="flex items-center gap-2 mt-2">
                            <Badge variant="secondary">Control: Standard</Badge>
                            <Badge className="bg-violet-500">Test: Agentic</Badge>
                        </div>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Confidence Level</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-4xl font-bold text-violet-600">99.5%</div>
                        <p className="text-xs text-muted-foreground mt-1">
                            Statistically Significant (P &lt; 0.005)
                        </p>
                    </CardContent>
                </Card>
            </div>

            <Card className="col-span-4">
                <CardHeader>
                    <CardTitle>Performance Comparison</CardTitle>
                    <CardDescription>
                        Benchmarking against Generic ChatGPT and Junior Human Marketers
                    </CardDescription>
                </CardHeader>
                <CardContent>
                    <div className="h-[400px] w-full mt-4">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={abData} margin={{ top: 20, right: 30, left: 20, bottom: 5 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                                <XAxis dataKey="name" fontSize={12} tickLine={false} axisLine={false} />
                                <YAxis fontSize={12} tickLine={false} axisLine={false} />
                                <Tooltip
                                    contentStyle={{ borderRadius: "8px", border: "none", boxShadow: "0 4px 12px rgba(0,0,0,0.1)" }}
                                    cursor={{ fill: "transparent" }}
                                />
                                <Legend />
                                <Bar dataKey="Generic LLM" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                                <Bar dataKey="Human Junior" fill="#60a5fa" radius={[4, 4, 0, 0]} />
                                <Bar dataKey="BharatMarket AI" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                </CardContent>
            </Card>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Card>
                    <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                            <Users className="h-5 w-5" />
                            Qualitative Feedback
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <div className="p-4 bg-violet-50 dark:bg-violet-950/20 rounded-lg border border-violet-100 dark:border-violet-900">
                            <p className="text-sm italic">
                                "The jewelry captions for Dhanteras were spot on. Much better than the generic 'Happy Diwali' messages we usually get."
                            </p>
                            <p className="text-xs text-right mt-2 font-medium">- Jeweler, Jaipur</p>
                        </div>
                        <div className="p-4 bg-violet-50 dark:bg-violet-950/20 rounded-lg border border-violet-100 dark:border-violet-900">
                            <p className="text-sm italic">
                                "The Gujarati text for Navratri felt very natural, not like a translation."
                            </p>
                            <p className="text-xs text-right mt-2 font-medium">- Textile Owner, Surat</p>
                        </div>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader>
                        <CardTitle>Experiment Config</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-4 text-sm">
                        <div className="flex justify-between py-2 border-b">
                            <span className="text-muted-foreground">Model Version</span>
                            <span className="font-mono">gemini-1.5-flash</span>
                        </div>
                        <div className="flex justify-between py-2 border-b">
                            <span className="text-muted-foreground">Temperature</span>
                            <span className="font-mono">0.4</span>
                        </div>
                        <div className="flex justify-between py-2 border-b">
                            <span className="text-muted-foreground">RAG Source</span>
                            <span className="font-mono">Neo4j + Chroma</span>
                        </div>
                        <div className="flex justify-between py-2 border-b">
                            <span className="text-muted-foreground">Cultural Validator</span>
                            <span className="font-mono text-emerald-600">Enabled (Strict)</span>
                        </div>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}
