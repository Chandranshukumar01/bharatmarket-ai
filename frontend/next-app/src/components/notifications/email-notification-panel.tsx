"use client";

import { useState } from "react";
import { Button } from "../ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../ui/card";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { useToast } from "../../hooks/use-toast";

interface EmailNotificationPanelProps {
  campaignData?: {
    city: string;
    festival: string;
    business_type: string;
    expected_roi?: number;
    cultural_score?: number;
  };
}

export function EmailNotificationPanel({ campaignData }: EmailNotificationPanelProps) {
  const [email, setEmail] = useState("");
  const [userName, setUserName] = useState("");
  const [loading, setLoading] = useState(false);
  const { toast } = useToast();

  const sendCampaignEmail = async () => {
    if (!email || !userName) {
      toast({
        title: "Missing Information",
        description: "Please provide email and user name",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "";
      const response = await fetch(`${apiUrl}/emails/campaign-generated`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          to_email: email,
          user_name: userName,
          campaign_data: campaignData || {
            city: "jaipur",
            festival: "diwali",
            business_type: "jewelry",
          },
        }),
      });

      if (response.ok) {
        toast({
          title: "Email Sent",
          description: "Campaign notification email sent successfully!",
        });
      } else {
        throw new Error("Failed to send email");
      }
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to send email notification",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Email Notifications</CardTitle>
        <CardDescription>
          Send campaign notifications via email
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="email">Email Address</Label>
          <Input
            id="email"
            type="email"
            placeholder="user@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="userName">User Name</Label>
          <Input
            id="userName"
            placeholder="John Doe"
            value={userName}
            onChange={(e) => setUserName(e.target.value)}
          />
        </div>
        <Button 
          onClick={sendCampaignEmail} 
          disabled={loading}
          className="w-full"
        >
          {loading ? "Sending..." : "Send Campaign Email"}
        </Button>
      </CardContent>
    </Card>
  );
}
