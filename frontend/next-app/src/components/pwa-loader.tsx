"use client";

import { useEffect } from "react";

export function PWALoader() {
    useEffect(() => {
        if (typeof window !== "undefined" && "serviceWorker" in navigator) {
            import("../lib/pwa-setup").then(({ registerServiceWorker }) => {
                registerServiceWorker();
            });
        }
    }, []);
    return null;
}
