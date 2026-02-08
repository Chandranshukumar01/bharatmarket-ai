"use client";

import dynamic from 'next/dynamic';

const ABTestingContent = dynamic(() => import("../../../../components/analytics/ab-testing-content"), {
    ssr: false,
    loading: () => <div className="p-8 animate-pulse bg-slate-50 min-h-screen" />
});

export default function ABTestingPage() {
    return <ABTestingContent />;
}
