"use client";

import { useState } from "react";
import { Button } from "../ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../ui/card";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { Textarea } from "../ui/textarea";
import { useToast } from "../../hooks/use-toast";

interface WebhookIntegrationPanelProps {
  campaignData?: {
    city: string;
    festival: string;
    business_type: string;
    expected_roi?: number;
    cultural_score?: number;
  };
}

export function WebhookIntegrationPanel({ campaignData }: WebhookIntegrationPanelProps) {
  const [webhookUrl, setWebhookUrl] = useState("");
  const [event, setEvent] = useState("campaign.created");
  const [payload, setPayload] = useState("{}");
  const [loading, setLoading] = useState(false);
  const { toast } = useToast();

  const sendWebhook = async () => {
    if (!webhookUrl) {
      toast({
        title: "Missing URL",
        description: "Please provide a webhook URL",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "";
      const response = await fetch(`${apiUrl}/webhooks/send`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: webhookUrl,
          event: event,
          payload: JSON.parse(payload),
        }),
      });

      if (response.ok) {
        toast({
          title: "Webhook Sent",
          description: "Webhook notification sent successfully!",
        });
      } else {
        throw new Error("Failed to send webhook");
      }
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to send webhook notification",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const notifyCampaignCreated = async () => {
    if (!webhookUrl) {
      toast({
        title: "Missing URL",
        description: "Please provide a webhook URL",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "";
      const response = await fetch(`${apiUrl}/webhooks/notify/campaign-created`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          urls: [webhookUrl],
          campaign_data: campaignData || {
            city: "jaipur",
            festival: "diwali",
            business_type: "jewelry",
            expected_roi: 2.5,
            cultural_score: 8.5,
          },
        }),
      });

      if (response.ok) {
        toast({
          title: "Notification Sent",
          description: "Campaign creation webhook sent successfully!",
        });
      } else {
        throw new Error("Failed to send notification");
      }
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to send campaign notification",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Webhook Integrations</CardTitle>
        <CardDescription>
          Send webhooks to external services like Zapier, Make.com
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="webhookUrl">Webhook URL</Label>
          <Input
            id="webhookUrl"
            placeholder="https://hooks.zapier.com/hooks/catch/..."
            value={webhookUrl}
            onChange={(e) => setWebhookUrl(e.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="event">Event Type</Label>
          <Input
            id="event"
            placeholder="campaign.created"
            value={event}
            onChange={(e) => setEvent(e.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="payload">Payload (JSON)</Label>
          <Textarea
            id="payload"
            placeholder='{"key": "value"}'
            value={payload}
            onChange={(e) => setPayload(e.target.value)}
            rows={3}
          />
        </div>
        <div className="flex gap-2">
          <Button 
            onClick={sendWebhook} 
            disabled={loading}
            variant="outline"
            className="flex-1"
          >
            {loading ? "Sending..." : "Send Test Webhook"}
          </Button>
          <Button 
            onClick={notifyCampaignCreated} 
            disabled={loading}
            className="flex-1"
          >
            {loading ? "Sending..." : "Notify Campaign Created"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
