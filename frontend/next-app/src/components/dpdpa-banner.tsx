"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { Alert, AlertDescription, AlertTitle } from "src/components/ui/alert";
import { Button } from "src/components/ui/button";
import { Shield, X } from "lucide-react";

const BANNER_STORAGE_KEY = "dpdpa-banner-dismissed";

export function DPDPAComplianceBanner() {
  const [isMounted, setIsMounted] = useState(false);
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setIsMounted(true);
  }, []);

  useEffect(() => {
    if (isMounted) {
        // Check if user has dismissed the banner
        const dismissed = typeof window !== 'undefined' ? localStorage.getItem(BANNER_STORAGE_KEY) : 'true';
        if (!dismissed) {
          // eslint-disable-next-line react-hooks/set-state-in-effect
          setIsVisible(true);
        }
    }
  }, [isMounted]);

  const handleDismiss = () => {
    if (typeof window !== 'undefined') {
        localStorage.setItem(BANNER_STORAGE_KEY, "true");
    }
    setIsVisible(false);
  };

  if (!isMounted || !isVisible) {
    return null;
  }

  return (
    <Alert className="mb-4 border-blue-500/50 bg-blue-500/10 relative">
      <Shield className="h-4 w-4 text-blue-500" />
      <AlertTitle className="text-blue-700 dark:text-blue-300">
        DPDPA 2023 Compliance
      </AlertTitle>
      <AlertDescription className="text-blue-600 dark:text-blue-400 flex items-center justify-between gap-4">
        <span>
          BharatMarket AI is compliant with India&apos;s Digital Personal Data Protection Act 2023.
          Manage your data rights and consent preferences.
        </span>
        <div className="flex items-center gap-2 shrink-0">
          <Button variant="outline" size="sm" asChild className="border-blue-500/50 hover:bg-blue-500/20">
            <Link href="/privacy">
              Manage Privacy
            </Link>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleDismiss}
            className="h-8 w-8 p-0 hover:bg-blue-500/20"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>
      </AlertDescription>
    </Alert>
  );
}
