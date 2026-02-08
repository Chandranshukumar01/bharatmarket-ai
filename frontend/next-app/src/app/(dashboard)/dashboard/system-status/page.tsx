"use client";

import dynamic from 'next/dynamic';

const SystemStatusContent = dynamic(() => import("../../../../components/analytics/system-status-content"), {
    ssr: false,
    loading: () => <div className="p-8 animate-pulse bg-slate-50 min-h-screen" />
});

export default function SystemStatusPage() {
    return <SystemStatusContent />;
}
