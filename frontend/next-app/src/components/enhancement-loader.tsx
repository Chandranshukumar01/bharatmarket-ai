"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { accessibilityManager } from "src/lib/accessibility-manager";
import { layoutManager } from "src/lib/layout-manager";
import { dataCleanupManager } from "src/lib/data-cleanup-manager";

/**
 * EnhancementLoader
 * Initializes all background professional enhancement services
 * - Keyboard navigation & accessibility
 * - Responsive layout management
 * - Automated data cleanup
 */
export function EnhancementLoader() {
    const router = useRouter();

    useEffect(() => {
        if (typeof window !== "undefined") {
            // Initialize singletons
            const a11y = accessibilityManager;
            const layout = layoutManager;
            const cleanup = dataCleanupManager;

            // Inject router for SPA navigation
            a11y.setRouter(router);

            console.log("Professional enhancements initialized:", {
                a11y: "Keyboard navigation ready (Ctrl+1-4)",
                layout: `Breakpoint tracking active (${layout.getCurrentBreakpoint()})`,
                cleanup: "Background maintenance scheduled"
            });

            // Cleanup on unmount if needed
            return () => {
                layout.destroy();
                cleanup.destroy();
            };
        }
    }, []);

    return null;
}
