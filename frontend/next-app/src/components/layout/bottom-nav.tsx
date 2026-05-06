"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "src/lib/utils";
import {
    LayoutDashboard,
    PlusCircle,
    History,
    Lightbulb,
    Settings,
} from "lucide-react";
import { useEffect, useState } from "react";

const bottomRoutes = [
    {
        label: "Home",
        icon: LayoutDashboard,
        href: "/dashboard",
        color: "text-sky-500",
    },
    {
        label: "Create",
        icon: PlusCircle,
        href: "/dashboard/generate",
        color: "text-violet-500",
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
        label: "Settings",
        icon: Settings,
        href: "/dashboard/settings",
    },
];

export function BottomNav() {
    const pathname = usePathname();
    const [isMounted, setIsMounted] = useState(false);

    useEffect(() => {
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setIsMounted(true);
    }, []);

    if (!isMounted) {
        return null;
    }

    return (
        <nav className="md:hidden fixed bottom-0 left-0 right-0 z-[90] bg-white border-t border-gray-200 safe-area-pb">
            <div className="flex items-center justify-around h-16">
                {bottomRoutes.map((route) => {
                    const isActive = pathname === route.href;
                    return (
                        <Link
                            key={route.href}
                            href={route.href}
                            className={cn(
                                "flex flex-col items-center justify-center flex-1 h-full min-h-[44px]",
                                "transition-colors duration-200",
                                isActive ? "text-orange-600" : "text-gray-500"
                            )}
                        >
                            <route.icon
                                className={cn(
                                    "h-5 w-5 mb-0.5",
                                    isActive ? route.color : "text-gray-400"
                                )}
                            />
                            <span className="text-[10px] font-medium leading-tight">
                                {route.label}
                            </span>
                        </Link>
                    );
                })}
            </div>
        </nav>
    );
}
