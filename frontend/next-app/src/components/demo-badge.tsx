"use client";
import { useEffect, useState } from "react";
import { FlaskConical, X } from "lucide-react";

export default function DemoBadge() {
    const [isDemoMode, setIsDemoMode] = useState(false);
    const [isVisible, setIsVisible] = useState(true);

    useEffect(() => {
        const checkStatus = async () => {
            try {
                const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/health`);
                if (res.ok) {
                    const data = await res.json();
                    if (data.simulation_mode) setIsDemoMode(true);
                } else {
                    // API error implies degraded mode
                    setIsDemoMode(true);
                }
            } catch (error) {
                // Network error implies degraded mode
                setIsDemoMode(true);
            }
        };
        checkStatus();
    }, []);

    if (!isDemoMode || !isVisible) return null;

    return (
        <div className="fixed bottom-4 right-4 z-50 animate-in slide-in-from-bottom-5 fade-in duration-700">
            <div className="bg-yellow-100/90 dark:bg-yellow-900/40 text-yellow-800 dark:text-yellow-200 border border-yellow-200 dark:border-yellow-800 shadow-lg backdrop-blur-sm rounded-full px-4 py-2 flex items-center gap-2 text-xs font-medium hover:bg-yellow-200/90 dark:hover:bg-yellow-900/60 transition-colors cursor-default">
                <FlaskConical className="w-3.5 h-3.5" />
                <span>Demo Configuration</span>
                <button
                    onClick={() => setIsVisible(false)}
                    className="ml-2 hover:bg-yellow-500/20 rounded-full p-0.5 transition-colors"
                >
                    <X className="w-3 h-3" />
                </button>
            </div>
        </div>
    );
}
