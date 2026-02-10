"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/hooks/use-toast";
import { Download, FileText } from "lucide-react";

interface PDFExportPanelProps {
  campaigns?: Array<{
    city: string;
    festival: string;
    business_type: string;
    expected_roi?: number;
    cultural_score?: number;
    created_at?: string;
  }>;
}

export function PDFExportPanel({ campaigns }: PDFExportPanelProps) {
  const [loading, setLoading] = useState(false);
  const { toast } = useToast();

  const downloadSampleReport = async () => {
    setLoading(true);
    try {
      const response = await fetch("/api/v1/pdf/campaigns/download", {
        method: "GET",
      });

      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `campaign-report-${new Date().toISOString().split("T")[0]}.pdf`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);

        toast({
          title: "PDF Downloaded",
          description: "Campaign report downloaded successfully!",
        });
      } else {
        throw new Error("Failed to generate PDF");
      }
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to generate PDF report",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const generateCustomReport = async () => {
    if (!campaigns || campaigns.length === 0) {
      toast({
        title: "No Data",
        description: "No campaign data available for report",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    try {
      const response = await fetch("/api/v1/pdf/campaigns/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ campaigns }),
      });

      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `custom-campaign-report-${new Date().toISOString().split("T")[0]}.pdf`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);

        toast({
          title: "PDF Generated",
          description: "Custom campaign report generated successfully!",
        });
      } else {
        throw new Error("Failed to generate PDF");
      }
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to generate custom PDF report",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FileText className="h-5 w-5" />
          PDF Export
        </CardTitle>
        <CardDescription>
          Generate and download PDF reports for campaigns
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex gap-2">
          <Button
            onClick={downloadSampleReport}
            disabled={loading}
            variant="outline"
            className="flex-1"
          >
            <Download className="h-4 w-4 mr-2" />
            {loading ? "Generating..." : "Download Sample"}
          </Button>
          <Button
            onClick={generateCustomReport}
            disabled={loading || !campaigns?.length}
            className="flex-1"
          >
            <Download className="h-4 w-4 mr-2" />
            {loading ? "Generating..." : "Generate Report"}
          </Button>
        </div>
        {campaigns && campaigns.length > 0 && (
          <p className="text-sm text-muted-foreground">
            Report will include {campaigns.length} campaign(s)
          </p>
        )}
      </CardContent>
    </Card>
  );
}
