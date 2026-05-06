"use client";

import Link from "next/link";
import { ArrowRight, Play, TrendingUp } from "lucide-react";
import { SignInButton, SignUpButton, SignedIn, SignedOut, UserButton } from "@clerk/nextjs";
import { Badge } from "src/components/ui/badge";
import { Card, CardHeader, CardTitle, CardDescription } from "src/components/ui/card";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-orange-50 via-amber-50 to-yellow-50">
      {/* Navigation */}
      <nav className="flex justify-between items-center px-8 py-4 max-w-7xl mx-auto">
        <h1 className="text-2xl font-bold text-orange-600">BharatMarket AI</h1>
        <div className="flex gap-4 items-center">
          <SignedOut>
            <SignInButton mode="modal">
              <button className="px-4 py-2 text-orange-600 hover:text-orange-800 font-medium">
                Sign In
              </button>
            </SignInButton>
            <SignUpButton mode="modal">
              <button className="px-4 py-2 bg-orange-600 text-white rounded-lg hover:bg-orange-700 font-medium">
                Get Started
              </button>
            </SignUpButton>
          </SignedOut>
          <SignedIn>
            <Link href="/dashboard" className="px-4 py-2 bg-orange-600 text-white rounded-lg hover:bg-orange-700 font-medium">
              Dashboard
            </Link>
            <UserButton afterSignOutUrl="/" />
          </SignedIn>
        </div>
      </nav>

      {/* Hero Section */}
      <main className="max-w-7xl mx-auto px-8 py-20">
        <div className="text-center">
          <Badge variant="outline" className="mb-4 border-orange-200 text-orange-600 bg-orange-50 px-4 py-1">
            Revolutionizing Tier 2 & 3 Retail Intelligence
          </Badge>
          <h2 className="text-5xl md:text-7xl font-black text-gray-900 mb-6 tracking-tight">
            Stop Guessing.
            <br />
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-orange-600 to-amber-600">Optimize Revenue.</span>
          </h2>
          <p className="text-xl text-gray-600 mb-10 max-w-3xl mx-auto leading-relaxed">
            The only Hyperlocal AI platform that combines <strong>Agentic Workflows</strong> with <strong>Revenue Attribution</strong>.
            Tailored for Indian SME growth in Jaipur, Surat, Lucknow, and beyond.
          </p>
          <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
            <SignedOut>
              <SignUpButton mode="modal">
                <button className="px-8 py-4 bg-orange-600 text-white text-lg rounded-xl hover:bg-orange-700 font-semibold shadow-lg flex items-center gap-2 group">
                  Start Growth Journey <ArrowRight className="h-5 w-5 group-hover:translate-x-1 transition-transform" />
                </button>
              </SignUpButton>
            </SignedOut>
            <SignedIn>
              <Link href="/dashboard" className="px-8 py-4 bg-orange-600 text-white text-lg rounded-xl hover:bg-orange-700 font-semibold shadow-lg">
                Go to Dashboard
              </Link>
            </SignedIn>
            <Link href="/dashboard/demo" className="px-8 py-4 bg-white text-gray-900 border-2 border-gray-200 text-lg rounded-xl hover:bg-gray-50 font-semibold flex items-center gap-2 group">
               Try Live Simulator <Play className="h-4 w-4 fill-current group-hover:scale-110 transition-transform" />
            </Link>
          </div>
        </div>

        {/* Value Proposition Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mt-24">
          <Card className="bg-white/80 backdrop-blur-sm border-orange-100 hover:shadow-xl transition-all duration-300 group">
            <CardHeader>
              <div className="h-12 w-12 bg-orange-100 rounded-lg flex items-center justify-center text-2xl mb-2 group-hover:scale-110 transition-transform">🎯</div>
              <CardTitle>Predictive LTV</CardTitle>
              <CardDescription>
                AI-powered demand forecasting for 20+ regional festivals. Know exactly what will sell before you stock up.
              </CardDescription>
            </CardHeader>
          </Card>
          <Card className="bg-white/80 backdrop-blur-sm border-orange-100 hover:shadow-xl transition-all duration-300 group">
            <CardHeader>
              <div className="h-12 w-12 bg-violet-100 rounded-lg flex items-center justify-center text-2xl mb-2 group-hover:scale-110 transition-transform">✨</div>
              <CardTitle>Cultural Intelligence</CardTitle>
              <CardDescription>
                Hyper-localized campaigns in 9+ languages. 99.9% cultural safety validated by regional agent experts.
              </CardDescription>
            </CardHeader>
          </Card>
          <Card className="bg-white/80 backdrop-blur-sm border-orange-100 hover:shadow-xl transition-all duration-300 group">
            <CardHeader>
              <div className="h-12 w-12 bg-emerald-100 rounded-lg flex items-center justify-center text-2xl mb-2 group-hover:scale-110 transition-transform">📈</div>
              <CardTitle>Revenue Attribution</CardTitle>
              <CardDescription>
                Don&apos;t just send messages. Track every rupee from campaign to purchase using our Neo4j graph engine.
              </CardDescription>
            </CardHeader>
          </Card>
        </div>

        {/* Business Impact Section */}
        <div className="mt-32 p-8 md:p-16 rounded-[2.5rem] bg-zinc-900 text-white shadow-2xl relative overflow-hidden">
          <div className="absolute top-0 right-0 p-8 opacity-10">
             <TrendingUp className="h-64 w-64" />
          </div>
          <div className="relative z-10 grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
            <div className="space-y-6">
              <Badge className="bg-orange-600 hover:bg-orange-700 border-none">The Bridge Difference</Badge>
              <h3 className="text-4xl font-bold leading-tight text-white">Engineering serving the Economics of Growth.</h3>
              <p className="text-zinc-400 text-lg">
                We bridge the gap between complex AI/ML systems and Tier 2/3 business reality. Our zero-cost infrastructure ensures you get enterprise-grade insights without the enterprise price tag.
              </p>
              <div className="grid grid-cols-2 gap-6 pt-4">
                <div>
                  <div className="text-3xl font-bold text-orange-500">2.3x</div>
                  <div className="text-xs text-zinc-500 uppercase tracking-widest mt-1">Average ROI Uplift</div>
                </div>
                <div>
                  <div className="text-3xl font-bold text-orange-500">₹0</div>
                  <div className="text-xs text-zinc-500 uppercase tracking-widest mt-1">Infrastructure Cost</div>
                </div>
              </div>
            </div>
            <div className="bg-white/5 rounded-2xl p-6 border border-white/10 backdrop-blur-md">
              <div className="space-y-4">
                <div className="flex justify-between items-center text-sm border-b border-white/10 pb-2">
                  <span className="text-zinc-400">Campaign Model</span>
                  <span className="text-orange-500 font-mono">Agentic-v4.2</span>
                </div>
                <div className="flex justify-between items-center text-sm border-b border-white/10 pb-2">
                  <span className="text-zinc-400">Attribution Depth</span>
                  <span className="text-orange-500 font-mono">Multi-touch Graph</span>
                </div>
                <div className="flex justify-between items-center text-sm">
                  <span className="text-zinc-400">Optimization Goal</span>
                  <span className="text-orange-500 font-mono">Max Net Margin</span>
                </div>
                <div className="mt-8 pt-4">
                   <div className="h-2 w-full bg-zinc-800 rounded-full overflow-hidden">
                      <div className="h-full bg-orange-600 w-4/5 animate-pulse" />
                   </div>
                   <div className="flex justify-between mt-2 text-[10px] uppercase font-bold text-zinc-500 tracking-tighter">
                      <span>Analyzing Jaipur Market</span>
                      <span>85% Confidence</span>
                   </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="text-center py-8 text-gray-500 text-sm">
        © 2026 BharatMarket AI. Built for Indian SMEs with ❤️
      </footer>
    </div>
  );
}
