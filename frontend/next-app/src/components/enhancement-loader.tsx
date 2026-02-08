"use client";

import { useEffect } from "react";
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
    useEffect(() => {
        if (typeof window !== "undefined") {
            // Initialize singletons (they self-initialize in constructor, but accessing them ensures they are created)
            const a11y = accessibilityManager;
            const layout = layoutManager;
            const cleanup = dataCleanupManager;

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
