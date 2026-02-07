"use client";

import Link from "next/link";
import { SignInButton, SignUpButton, SignedIn, SignedOut, UserButton } from "@clerk/nextjs";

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
          <h2 className="text-5xl font-bold text-gray-900 mb-6">
            Hyperlocal Marketing Intelligence
            <br />
            <span className="text-orange-600">for Indian SMEs</span>
          </h2>
          <p className="text-xl text-gray-600 mb-8 max-w-2xl mx-auto">
            AI-powered festival marketing campaigns tailored for Tier 2 & 3 cities.
            Generate culturally relevant content that resonates with your local audience.
          </p>
          <div className="flex gap-4 justify-center">
            <SignedOut>
              <SignUpButton mode="modal">
                <button className="px-8 py-4 bg-orange-600 text-white text-lg rounded-xl hover:bg-orange-700 font-semibold shadow-lg">
                  Start Free Trial
                </button>
              </SignUpButton>
            </SignedOut>
            <SignedIn>
              <Link href="/dashboard" className="px-8 py-4 bg-orange-600 text-white text-lg rounded-xl hover:bg-orange-700 font-semibold shadow-lg">
                Go to Dashboard
              </Link>
            </SignedIn>
          </div>
        </div>

        {/* Features Grid */}
        <div className="grid md:grid-cols-3 gap-8 mt-20">
          <div className="bg-white p-6 rounded-xl shadow-sm border border-orange-100">
            <div className="text-3xl mb-4">🎯</div>
            <h3 className="text-xl font-semibold mb-2">Festival Predictions</h3>
            <p className="text-gray-600">AI-powered demand forecasting for regional festivals like Diwali, Holi, and Navratri.</p>
          </div>
          <div className="bg-white p-6 rounded-xl shadow-sm border border-orange-100">
            <div className="text-3xl mb-4">✨</div>
            <h3 className="text-xl font-semibold mb-2">Campaign Generation</h3>
            <p className="text-gray-600">Create WhatsApp, SMS, and social media campaigns in Hindi, Gujarati, and regional languages.</p>
          </div>
          <div className="bg-white p-6 rounded-xl shadow-sm border border-orange-100">
            <div className="text-3xl mb-4">📊</div>
            <h3 className="text-xl font-semibold mb-2">Analytics</h3>
            <p className="text-gray-600">Track performance metrics and optimize your marketing strategy with real-time insights.</p>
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
