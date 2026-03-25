import { Sidebar } from "../../components/layout/sidebar";
import { TopNav } from "../../components/layout/topnav";
import { BottomNav } from "../../components/layout/bottom-nav";
import DemoBadge from "../../components/demo-badge";
import { DashboardShell } from "../../components/dashboard-shell";

export default function DashboardLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <div className="h-full relative font-inter">
            <div className="hidden h-full md:flex md:w-72 md:flex-col md:fixed md:inset-y-0 z-[80] bg-gray-900">
                <Sidebar />
            </div>
            <main className="md:pl-72 pb-16 md:pb-0">
                <TopNav />
                <DashboardShell>{children}</DashboardShell>
            </main>
            <DemoBadge />
            <BottomNav />
        </div>
    );
}
