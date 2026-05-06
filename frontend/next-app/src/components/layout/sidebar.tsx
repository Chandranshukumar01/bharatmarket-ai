"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "src/lib/utils";
import {
    LayoutDashboard,
    PlusCircle,
    History,
    Settings,
    ShieldCheck,
    Menu,
    FlaskConical,
    Lightbulb,
    Moon,
    Sun,
    Activity,
    Rocket,
    Users
} from "lucide-react";
import { Button } from "src/components/ui/button";
import { Sheet, SheetContent, SheetTrigger } from "src/components/ui/sheet";
import { useState, useEffect } from "react";
import { themeManager } from "src/lib/theme-manager";

const routes = [
    {
        label: "Live Simulator",
        icon: Rocket,
        href: "/dashboard/demo",
        color: "text-orange-500",
    },
    {
        label: "Overview",
        icon: LayoutDashboard,
        href: "/dashboard",
        color: "text-sky-500",
    },
    {
        label: "New Campaign",
        icon: PlusCircle,
        href: "/dashboard/generate",
        color: "text-violet-500",
    },
    {
        label: "A/B Testing",
        icon: FlaskConical,
        href: "/dashboard/ab-testing",
        color: "text-indigo-400",
    },
    {
        label: "Segmentation",
        icon: Users,
        href: "/dashboard/segmentation",
        color: "text-teal-500",
    },
    {
        label: "Insights",
        icon: Lightbulb,
        href: "/dashboard/insights",
        color: "text-yellow-500",
    },
    {
        label: "History",
        icon: History,
        href: "/dashboard/history",
        color: "text-pink-700",
    },
    {
        label: "Evaluation",
        icon: ShieldCheck,
        href: "/dashboard/evaluation",
        color: "text-emerald-500",
    },
    {
        label: "System Status",
        icon: Activity,
        href: "/dashboard/system-status",
        color: "text-blue-500",
    },
    {
        label: "Settings",
        icon: Settings,
        href: "/dashboard/settings",
    },
];

export function Sidebar() {
    const pathname = usePathname();
    const [isMounted, setIsMounted] = useState(false);
    const [theme, setTheme] = useState(() => themeManager.getResolvedTheme());

    useEffect(() => {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setIsMounted(true);
        const unsubscribe = themeManager.subscribe(() => {
            setTheme(themeManager.getResolvedTheme());
        });
        return unsubscribe;
    }, []);

    const toggleTheme = () => {
        themeManager.toggleTheme();
    };

    return (
        <div className="space-y-4 py-4 flex flex-col h-full bg-[#111827] text-white">
            <div className="px-3 py-2 flex-1">
                <Link href="/dashboard" className="flex items-center pl-3 mb-10">
                    <div className="relative w-8 h-8 mr-4">
                        <div className="w-full h-full bg-gradient-to-br from-indigo-500 to-purple-600 rounded-lg flex items-center justify-center font-bold text-xl">
                            B
                        </div>
                    </div>
                    <h1 className="text-xl font-bold">
                        BharatMarket
                    </h1>
                </Link>
                <div className="space-y-1">
                    {routes.map((route) => (
                        <Link
                            key={route.href}
                            href={route.href}
                            className={cn(
                                "text-sm group flex p-3 w-full justify-start font-medium cursor-pointer hover:text-white hover:bg-white/10 rounded-lg transition",
                                pathname === route.href ? "text-white bg-white/10" : "text-zinc-400",
                            )}
                        >
                            <div className="flex items-center flex-1">
                                <route.icon className={cn("h-5 w-5 mr-3", route.color)} />
                                {route.label}
                            </div>
                        </Link>
                    ))}
                </div>
            </div>

            {/* Theme Toggle */}
            <div className="px-6 py-4 border-t border-white/10">
                <Button
                    variant="ghost"
                    size="sm"
                    onClick={toggleTheme}
                    className="w-full justify-start text-zinc-400 hover:text-white hover:bg-white/10"
                >
                    {isMounted && theme === 'dark' ? (
                        <Moon className="h-4 w-4 mr-3 text-indigo-400" />
                    ) : (
                        <Sun className="h-4 w-4 mr-3 text-yellow-500" />
                    )}
                    {isMounted ? (theme === 'dark' ? 'Dark Mode' : 'Light Mode') : 'Theme'}
                </Button>
            </div>
        </div>
    );
}


export function MobileSidebar() {
    const [isMounted, setIsMounted] = useState(false);

    // Avoid hydration mismatch - use useEffect for mount detection
    useEffect(() => {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setIsMounted(true);
    }, []);

    if (!isMounted) {
        return null;
    }

    return (
        <Sheet>
            <SheetTrigger asChild>
                <Button variant="ghost" size="icon" className="md:hidden">
                    <Menu />
                </Button>
            </SheetTrigger>
            <SheetContent side="left" className="p-0 border-none">
                <Sidebar />
            </SheetContent>
        </Sheet>
    );
}
