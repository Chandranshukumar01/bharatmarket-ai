"use client";

import { useState, useEffect, useMemo } from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "src/components/ui/card";
import { Button } from "src/components/ui/button";
import { Progress } from "src/components/ui/progress";
import { Badge } from "src/components/ui/badge";
import {
    Play,
    ChevronRight,
    ChevronLeft,
    Rocket,
    Users,
    Target,
    TrendingUp,
    CheckCircle2,
    Zap,
    Flame,
    Clock,
    Award,
    RefreshCw,
    ArrowUpRight,
    ArrowDownRight
} from "lucide-react";
import { cn } from "src/lib/utils";
import confetti from "canvas-confetti";

type DemoStep = "welcome" | "setup" | "campaign" | "simulating" | "results";

export default function DemoSimulatorPage() {
    const [step, setStep] = useState<DemoStep>("welcome");
    const [progress, setProgress] = useState(0);
    const [businessType, setBusinessType] = useState("jewelry");
    const [budget, setBudget] = useState(5000);
    const [simProgress, setSimProgress] = useState(0);
    const [simDays, setSimDays] = useState(0);

    const steps: DemoStep[] = ["welcome", "setup", "campaign", "simulating", "results"];
    const currentStepIndex = steps.indexOf(step);

    const nextStep = () => {
        const next = steps[currentStepIndex + 1];
        if (next) setStep(next);
    };

    const prevStep = () => {
        const prev = steps[currentStepIndex - 1];
        if (prev) setStep(prev);
    };

    // Simulation logic
    useEffect(() => {
        if (step === "simulating") {
            const interval = setInterval(() => {
                setSimProgress(prev => {
                    if (prev >= 100) {
                        clearInterval(interval);
                        setStep("results");
                        confetti({
                            particleCount: 150,
                            spread: 70,
                            origin: { y: 0.6 },
                            colors: ['#6366f1', '#a855f7', '#ec4899']
                        });
                        return 100;
                    }
                    return prev + 2;
                });
                setSimDays(prev => Math.min(30, prev + 0.6));
            }, 50);
            return () => clearInterval(interval);
        }
    }, [step]);

    // Comparison Data
    const results = useMemo(() => ({
        blind: {
            revenue: 38400,
            roi: 0.8,
            customers: 1000,
            conversions: 24,
            cac: 208
        },
        ai: {
            revenue: 115200,
            roi: 2.3,
            customers: 412,
            conversions: 72,
            cac: 69
        }
    }), []);

    return (
        <div className="p-4 md:p-8 max-w-6xl mx-auto space-y-8 pb-20">
            {/* Header & Progress */}
            <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                <div>
                    <h2 className="text-3xl font-bold flex items-center gap-3">
                        <Rocket className="h-8 w-8 text-indigo-500" />
                        Live Growth Simulator
                    </h2>
                    <p className="text-muted-foreground mt-1">Experience the power of AI-driven revenue optimization in 2 minutes.</p>
                </div>
                <div className="flex items-center gap-2 bg-muted/50 p-2 rounded-lg border">
                    {steps.map((s, i) => (
                        <div
                            key={s}
                            className={cn(
                                "w-3 h-3 rounded-full transition-all duration-300",
                                i <= currentStepIndex ? "bg-indigo-500 scale-110" : "bg-zinc-300"
                            )}
                        />
                    ))}
                    <span className="text-xs font-bold ml-2 uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                        Step {currentStepIndex + 1}/5
                    </span>
                </div>
            </div>

            {/* Step Content */}
            <div className="min-h-[500px] flex items-center justify-center">
                {step === "welcome" && (
                    <div className="text-center max-w-2xl animate-in fade-in zoom-in duration-500">
                        <div className="inline-flex p-4 rounded-full bg-indigo-100 dark:bg-indigo-950 mb-6">
                            <Flame className="h-12 w-12 text-indigo-600" />
                        </div>
                        <h1 className="text-4xl font-extrabold mb-4 tracking-tight">The "Aha" Moment Starts Here</h1>
                        <p className="text-xl text-muted-foreground mb-8 leading-relaxed">
                            Stop shouting into the crowd. See how BharatMarket AI turns a ₹5,000 budget from a loss into a 3x profit engine.
                        </p>
                        <Button size="lg" onClick={nextStep} className="px-10 py-6 text-lg shadow-xl shadow-indigo-500/20">
                            Start Interaction <ChevronRight className="ml-2" />
                        </Button>
                    </div>
                )}

                {step === "setup" && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-8 w-full animate-in slide-in-from-bottom-8 duration-500">
                        <div className="space-y-6">
                            <h3 className="text-2xl font-bold">1. Setup Your Virtual Store</h3>
                            <p className="text-muted-foreground">Select your industry and starting monthly marketing budget to begin the simulation.</p>

                            <div className="space-y-4">
                                <label className="text-sm font-bold block">Business Type</label>
                                <div className="grid grid-cols-2 gap-3">
                                    {["jewelry", "textiles", "electronics", "food"].map(t => (
                                        <button
                                            key={t}
                                            onClick={() => setBusinessType(t)}
                                            className={cn(
                                                "p-4 rounded-xl border-2 transition-all text-left group",
                                                businessType === t ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-950/20" : "hover:border-indigo-200"
                                            )}
                                        >
                                            <span className="capitalize font-bold block">{t}</span>
                                            <span className="text-[10px] text-muted-foreground group-hover:text-indigo-500">High Festival Sensitivity</span>
                                        </button>
                                    ))}
                                </div>
                            </div>

                            <div className="space-y-4">
                                <div className="flex justify-between">
                                    <label className="text-sm font-bold">Marketing Budget (INR)</label>
                                    <span className="font-mono font-bold text-indigo-600">₹{budget.toLocaleString()}</span>
                                </div>
                                <input
                                    type="range"
                                    min="2000"
                                    max="20000"
                                    step="500"
                                    value={budget}
                                    onChange={(e) => setBudget(parseInt(e.target.value))}
                                    className="w-full accent-indigo-600"
                                />
                                <div className="flex justify-between text-[10px] text-muted-foreground font-mono">
                                    <span>₹2k (Local SME)</span>
                                    <span>₹20k (Growing Brand)</span>
                                </div>
                            </div>

                            <div className="flex gap-4 pt-4">
                                <Button variant="ghost" onClick={prevStep}><ChevronLeft /> Back</Button>
                                <Button onClick={nextStep} className="flex-1">Next: Configure Campaign <ChevronRight /></Button>
                            </div>
                        </div>
                        <Card className="bg-muted/30 border-dashed flex flex-col items-center justify-center p-8 text-center">
                            <Users className="h-16 w-16 text-muted-foreground mb-4 opacity-20" />
                            <h4 className="font-bold text-lg">Initial Reach</h4>
                            <p className="text-sm text-muted-foreground mt-2">Based on your budget, you could reach approx. <strong>1,200</strong> people with traditional "Blind Blast" marketing.</p>
                        </Card>
                    </div>
                )}

                {step === "campaign" && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-8 w-full animate-in slide-in-from-right-8 duration-500">
                         <div className="space-y-6">
                            <h3 className="text-2xl font-bold">2. Define Strategy</h3>
                            <p className="text-muted-foreground">The "Aha" moment: Compare a generic blast vs AI-optimized segments.</p>

                            <div className="space-y-4 p-4 rounded-xl border border-indigo-200 bg-indigo-50/30 dark:bg-indigo-950/10">
                                <h4 className="text-sm font-bold flex items-center gap-2 text-indigo-700 dark:text-indigo-400">
                                    <Target className="h-4 w-4" />
                                    AI-Optimized Selection
                                </h4>
                                <ul className="space-y-2">
                                    {[
                                        { name: "Champions", strategy: "Early Access (Full Margin)", roi: "4.2x" },
                                        { name: "At Risk", strategy: "15% Win-back Offer", roi: "1.8x" },
                                        { name: "Price Sensitive", strategy: "Flash Sale (20% Off)", roi: "1.5x" }
                                    ].map(s => (
                                        <li key={s.name} className="flex justify-between items-center text-xs p-2 bg-white dark:bg-zinc-900 rounded border">
                                            <span className="font-bold">{s.name}</span>
                                            <span className="text-muted-foreground">{s.strategy}</span>
                                            <Badge variant="outline" className="text-emerald-600">{s.roi} ROI</Badge>
                                        </li>
                                    ))}
                                </ul>
                            </div>

                            <div className="bg-amber-50 dark:bg-amber-950/10 border border-amber-200 p-4 rounded-xl space-y-2">
                                <h4 className="text-sm font-bold flex items-center gap-2 text-amber-700">
                                    <Users className="h-4 w-4" />
                                    Traditional "Blind Blast"
                                </h4>
                                <p className="text-[11px] text-amber-600">Sends the same 20% discount to all 1000+ customers. 40% will buy regardless (wasted margin), 60% won't engage (wasted spend).</p>
                            </div>

                            <div className="flex gap-4 pt-4">
                                <Button variant="ghost" onClick={prevStep}><ChevronLeft /> Back</Button>
                                <Button onClick={nextStep} className="flex-1 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 shadow-lg">
                                    <Zap className="mr-2 h-4 w-4 fill-current" /> Run Simulation
                                </Button>
                            </div>
                        </div>
                        <div className="flex items-center justify-center p-8 bg-zinc-950 rounded-2xl border shadow-2xl relative overflow-hidden group">
                            <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,_var(--tw-gradient-stops))] from-indigo-500/10 via-transparent to-transparent" />
                            <div className="relative text-center space-y-4">
                                <div className="p-4 bg-white/5 rounded-full inline-block animate-pulse">
                                    <Award className="h-16 w-16 text-indigo-400" />
                                </div>
                                <h4 className="text-white font-bold text-xl">Predicted Uplift</h4>
                                <div className="text-5xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 to-purple-400">
                                    +185%
                                </div>
                                <p className="text-zinc-500 text-sm">vs. Current Strategy</p>
                            </div>
                        </div>
                    </div>
                )}

                {step === "simulating" && (
                    <div className="text-center w-full max-w-xl space-y-8">
                        <div className="space-y-2">
                            <h3 className="text-3xl font-bold flex items-center justify-center gap-3">
                                <Clock className="h-8 w-8 text-indigo-500 animate-spin-slow" />
                                Simulating 30 Days...
                            </h3>
                            <p className="text-muted-foreground">Fast-forwarding time to observe per-customer engagement cycles.</p>
                        </div>

                        <div className="space-y-4">
                            <div className="flex justify-between text-sm font-mono">
                                <span className="flex items-center gap-2">
                                    <RefreshCw className="h-3 w-3 animate-spin" />
                                    Analyzing Day {Math.floor(simDays)}
                                </span>
                                <span>{simProgress}% Complete</span>
                            </div>
                            <Progress value={simProgress} className="h-4 bg-muted shadow-inner" indicatorClassName="bg-gradient-to-r from-indigo-500 to-purple-500" />
                        </div>

                        <div className="grid grid-cols-2 gap-4 text-left">
                            <div className="p-4 rounded-xl border bg-card">
                                <p className="text-[10px] uppercase font-bold text-muted-foreground mb-1">Live Revenue</p>
                                <p className="text-2xl font-bold font-mono">₹{Math.floor(results.ai.revenue * (simProgress/100)).toLocaleString()}</p>
                            </div>
                            <div className="p-4 rounded-xl border bg-card">
                                <p className="text-[10px] uppercase font-bold text-muted-foreground mb-1">Engagements</p>
                                <p className="text-2xl font-bold font-mono">{Math.floor(results.ai.conversions * (simProgress/100))}</p>
                            </div>
                        </div>
                    </div>
                )}

                {step === "results" && (
                    <div className="w-full space-y-8 animate-in zoom-in-95 fade-in duration-700">
                        <div className="text-center space-y-2">
                            <h3 className="text-4xl font-black tracking-tight text-transparent bg-clip-text bg-gradient-to-r from-emerald-500 to-indigo-600">The Revenue Flywheel in Action</h3>
                            <p className="text-muted-foreground">30-day impact comparison: Blind Marketing vs. BharatMarket AI</p>
                        </div>

                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                            {/* Blind Blast Card */}
                            <Card className="opacity-80 grayscale-[0.5] border-zinc-200">
                                <CardHeader className="bg-zinc-100 dark:bg-zinc-900 border-b">
                                    <div className="flex justify-between items-center">
                                        <CardTitle className="text-lg">Traditional "Blind Blast"</CardTitle>
                                        <Badge variant="outline">Current Strategy</Badge>
                                    </div>
                                </CardHeader>
                                <CardContent className="pt-6 space-y-6">
                                    <div className="grid grid-cols-2 gap-4">
                                        <div className="space-y-1">
                                            <p className="text-xs text-muted-foreground uppercase font-bold tracking-wider">Total Revenue</p>
                                            <p className="text-2xl font-bold">₹{results.blind.revenue.toLocaleString()}</p>
                                        </div>
                                        <div className="space-y-1">
                                            <p className="text-xs text-muted-foreground uppercase font-bold tracking-wider">Net ROI</p>
                                            <p className="text-2xl font-bold flex items-center gap-2">
                                                {results.blind.roi}x
                                                <ArrowDownRight className="h-5 w-5 text-red-500" />
                                            </p>
                                        </div>
                                    </div>
                                    <div className="p-4 bg-zinc-50 dark:bg-zinc-900 rounded-xl space-y-3">
                                        <div className="flex justify-between text-sm">
                                            <span>Conversions</span>
                                            <span className="font-bold">{results.blind.conversions}</span>
                                        </div>
                                        <Progress value={20} className="h-1 bg-zinc-200" />
                                        <p className="text-[10px] text-muted-foreground italic leading-relaxed">
                                            "Mostly low-value conversions. High margin leakage from offering discounts to customers who would have bought anyway."
                                        </p>
                                    </div>
                                </CardContent>
                            </Card>

                            {/* AI Card */}
                            <Card className="border-indigo-500 shadow-2xl shadow-indigo-500/20 relative overflow-hidden">
                                <div className="absolute top-0 right-0 p-2">
                                    <div className="animate-bounce bg-indigo-600 text-white text-[10px] font-bold px-2 py-1 rounded-full shadow-lg flex items-center gap-1">
                                        <CheckCircle2 className="h-3 w-3" /> Winner
                                    </div>
                                </div>
                                <CardHeader className="bg-indigo-600 text-white">
                                    <div className="flex justify-between items-center">
                                        <CardTitle className="text-lg">BharatMarket AI Platform</CardTitle>
                                        <Badge className="bg-white/20 hover:bg-white/30 text-white border-none">Optimized</Badge>
                                    </div>
                                </CardHeader>
                                <CardContent className="pt-6 space-y-6">
                                    <div className="grid grid-cols-2 gap-4">
                                        <div className="space-y-1">
                                            <p className="text-xs text-muted-foreground uppercase font-bold tracking-wider">Total Revenue</p>
                                            <p className="text-3xl font-black text-indigo-600 dark:text-indigo-400">₹{results.ai.revenue.toLocaleString()}</p>
                                        </div>
                                        <div className="space-y-1">
                                            <p className="text-xs text-muted-foreground uppercase font-bold tracking-wider">Net ROI</p>
                                            <p className="text-3xl font-black text-emerald-600 flex items-center gap-2">
                                                {results.ai.roi}x
                                                <ArrowUpRight className="h-6 w-6" />
                                            </p>
                                        </div>
                                    </div>
                                    <div className="p-4 bg-indigo-50 dark:bg-indigo-950/20 rounded-xl space-y-3 border border-indigo-100 dark:border-indigo-900">
                                        <div className="flex justify-between text-sm">
                                            <span className="font-semibold text-indigo-700 dark:text-indigo-300">Conversions</span>
                                            <span className="font-black text-indigo-700 dark:text-indigo-300">{results.ai.conversions}</span>
                                        </div>
                                        <Progress value={80} className="h-2 bg-indigo-200 dark:bg-indigo-900" indicatorClassName="bg-indigo-600" />
                                        <div className="grid grid-cols-2 gap-2 mt-2">
                                            <div className="text-[10px] bg-emerald-100 dark:bg-emerald-950/40 p-1.5 rounded text-emerald-700 dark:text-emerald-400 font-bold">
                                                +300% Growth
                                            </div>
                                            <div className="text-[10px] bg-indigo-100 dark:bg-indigo-950/40 p-1.5 rounded text-indigo-700 dark:text-indigo-400 font-bold">
                                                65% Margin Save
                                            </div>
                                        </div>
                                    </div>
                                </CardContent>
                            </Card>
                        </div>

                        <div className="bg-zinc-950 text-white p-8 rounded-2xl flex flex-col md:flex-row items-center gap-8 border shadow-2xl">
                            <div className="flex-1 space-y-4 text-center md:text-left">
                                <h4 className="text-2xl font-bold">Ready to see the code behind the curtain?</h4>
                                <p className="text-zinc-400 text-sm">This wasn't magic. It was a 7-layer predictive stack built on LangGraph, Neo4j, and K-Means clustering.</p>
                            </div>
                            <div className="flex gap-4">
                                <Button variant="outline" className="border-white/20 hover:bg-white/10" onClick={() => window.location.href='/dashboard'}>Go to Dashboard</Button>
                                <Button className="bg-white text-black hover:bg-zinc-200" onClick={() => setStep("welcome")}>Run New Scenario</Button>
                            </div>
                        </div>
                    </div>
                )}
            </div>

            {/* Custom Styles for Simulation */}
            <style jsx global>{`
                @keyframes spin-slow {
                    from { transform: rotate(0deg); }
                    to { transform: rotate(360deg); }
                }
                .animate-spin-slow {
                    animation: spin-slow 8s linear infinite;
                }
            `}</style>
        </div>
    );
}
