"use client";

import { Sidebar } from "../../components/layout/sidebar";
import { TopNav } from "../../components/layout/topnav";
import { BottomNav } from "../../components/layout/bottom-nav";
import DemoBadge from "../../components/demo-badge";
import { useEffect } from "react";

// Smart Warm-up: Silently wake up the Render backend when dashboard loads
function useSmartWarmup() {
    useEffect(() => {
        // Fire-and-forget ping to health endpoint
        fetch(`${process.env.NEXT_PUBLIC_API_URL}/health`, {
            method: 'GET',
            mode: 'no-cors' // Don't care about response, just waking it up
        }).catch(err => console.log("Warm-up ping dispatched"));
    }, []);
}

export default function DashboardLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    useSmartWarmup(); // Activate warm-up logic

    return (
        <div className="h-full relative font-inter">
            <div className="hidden h-full md:flex md:w-72 md:flex-col md:fixed md:inset-y-0 z-[80] bg-gray-900">
                <Sidebar />
            </div>
            <main className="md:pl-72 pb-16 md:pb-0">
                <TopNav />
                {children}
            </main>
            <DemoBadge />
            <BottomNav />
        </div>
    );
}
