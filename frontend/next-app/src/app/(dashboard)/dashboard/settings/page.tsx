"use client";

import { useState, useEffect } from "react";
import { useAuth, useUser } from "@clerk/nextjs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "src/components/ui/card";
import { Button } from "src/components/ui/button";
import { Input } from "src/components/ui/input";
import { Label } from "src/components/ui/label";
import { Checkbox } from "src/components/ui/checkbox";
import {
    User,
    Building2,
    Bell,
    Shield,
    Save,
    Globe,
    Webhook,
    Loader2,
    CheckCircle2,
    Moon,
    Sun
} from "lucide-react";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue
} from "src/components/ui/select";
<<<<<<< HEAD
import { EmailNotificationPanel } from "src/components/notifications/email-notification-panel";
import { WebhookIntegrationPanel } from "src/components/integrations/webhook-integration-panel";
=======
>>>>>>> origin/main

export default function SettingsPage() {
    const { isLoaded: authLoaded } = useAuth();
    const { user, isLoaded: userLoaded } = useUser();
    const [saving, setSaving] = useState(false);
    const [saved, setSaved] = useState(false);
    const [theme, setTheme] = useState<"light" | "dark">("light");

    // Form state
    const [businessName, setBusinessName] = useState("");
    const [city, setCity] = useState("mumbai");
    const [businessType, setBusinessType] = useState("retail");
    const [notifications, setNotifications] = useState(true);
    const [webhookUrl, setWebhookUrl] = useState("");

    useEffect(() => {
        // Load theme from localStorage
        const savedTheme = localStorage.getItem("theme") as "light" | "dark";
        if (savedTheme) {
            setTheme(savedTheme);
        } else if (window.matchMedia("(prefers-color-scheme: dark)").matches) {
            setTheme("dark");
        }

        if (user) {
            setBusinessName(user.publicMetadata?.businessName as string || user.firstName + "'s Business");
        }
    }, [user]);

    const toggleTheme = () => {
        const newTheme = theme === "light" ? "dark" : "light";
        setTheme(newTheme);
        document.documentElement.classList.toggle("dark", newTheme === "dark");
        localStorage.setItem("theme", newTheme);
    };

    const handleSave = async () => {
        setSaving(true);
        // Simulate API call
        await new Promise(resolve => setTimeout(resolve, 1000));
        setSaving(false);
        setSaved(true);
        setTimeout(() => setSaved(false), 3000);
    };

    if (!authLoaded || !userLoaded) {
        return (
            <div className="flex h-screen items-center justify-center">
                <Loader2 className="h-8 w-8 animate-spin text-primary" />
            </div>
        );
    }

    return (
        <div className="p-8 max-w-4xl mx-auto">
            <div className="flex justify-between items-center mb-8">
                <div>
                    <h2 className="text-3xl font-bold">Settings</h2>
                    <p className="text-muted-foreground">Manage your account and platform preferences</p>
                </div>
                <Button
                    onClick={handleSave}
                    disabled={saving}
                    className="min-w-[120px]"
                >
                    {saving ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : saved ? <CheckCircle2 className="h-4 w-4 mr-2" /> : <Save className="h-4 w-4 mr-2" />}
                    {saving ? "Saving..." : saved ? "Saved" : "Save Changes"}
                </Button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
                {/* Navigation Sidebar (Mobile Sticky/Desktop Side) */}
                <div className="space-y-1">
                    <Button variant="ghost" className="w-full justify-start gap-2 bg-muted/50">
                        <User className="h-4 w-4" />
                        Profile
                    </Button>
                    <Button variant="ghost" className="w-full justify-start gap-2">
                        <Building2 className="h-4 w-4" />
                        Business Info
                    </Button>
                    <Button variant="ghost" className="w-full justify-start gap-2">
                        <Globe className="h-4 w-4" />
                        Localization
                    </Button>
                    <Button variant="ghost" className="w-full justify-start gap-2">
                        <Webhook className="h-4 w-4" />
                        Integrations
                    </Button>
                    <Button variant="ghost" className="w-full justify-start gap-2 text-destructive hover:text-destructive hover:bg-destructive/10">
                        <Shield className="h-4 w-4" />
                        Security
                    </Button>
                </div>

                {/* Main Settings Area */}
                <div className="md:col-span-2 space-y-6">
<<<<<<< HEAD
                    {/* Infrastructure Status (Advanced Portfolio) */}
                    <div className="md:hidden">
                        <FreeTierStatus />
                    </div>

=======
>>>>>>> origin/main
                    {/* Appearance */}
                    <Card>
                        <CardHeader>
                            <CardTitle>Appearance</CardTitle>
                            <CardDescription>Customize how BharatMarket AI looks on your screen</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            <div className="flex items-center justify-between">
                                <div className="space-y-0.5">
                                    <Label>Theme Mode</Label>
                                    <p className="text-xs text-muted-foreground">Switch between light and dark mode</p>
                                </div>
                                <Button variant="outline" size="icon" onClick={toggleTheme}>
                                    {theme === "light" ? <Sun className="h-[1.2rem] w-[1.2rem]" /> : <Moon className="h-[1.2rem] w-[1.2rem]" />}
                                </Button>
                            </div>
                        </CardContent>
                    </Card>

                    {/* Profile */}
                    <Card>
                        <CardHeader>
                            <CardTitle>Business Profile</CardTitle>
                            <CardDescription>Your public business identity for campaign generation</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            <div className="grid gap-2">
                                <Label htmlFor="business-name">Business Name</Label>
                                <Input
                                    id="business-name"
                                    value={businessName}
                                    onChange={(e) => setBusinessName(e.target.value)}
                                />
                            </div>
                            <div className="grid grid-cols-2 gap-4">
                                <div className="grid gap-2">
                                    <Label>Default City</Label>
                                    <Select value={city} onValueChange={setCity}>
                                        <SelectTrigger>
                                            <SelectValue />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="mumbai">Mumbai</SelectItem>
                                            <SelectItem value="jaipur">Jaipur</SelectItem>
                                            <SelectItem value="lucknow">Lucknow</SelectItem>
                                            <SelectItem value="surat">Surat</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>
                                <div className="grid gap-2">
                                    <Label>Business Type</Label>
                                    <Select value={businessType} onValueChange={setBusinessType}>
                                        <SelectTrigger>
                                            <SelectValue />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="jewelry">Jewelry</SelectItem>
                                            <SelectItem value="textiles">Textiles</SelectItem>
                                            <SelectItem value="electronics">Electronics</SelectItem>
                                            <SelectItem value="retail">Retail</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>
                            </div>
                        </CardContent>
                    </Card>

                    {/* Notifications */}
                    <Card>
                        <CardHeader>
                            <CardTitle>Notifications</CardTitle>
                            <CardDescription>Control how you receive alerts and reports</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            <div className="flex items-center justify-between">
                                <div className="space-y-0.5">
                                    <Label>Weekly Performance Reports</Label>
                                    <p className="text-xs text-muted-foreground">Receive a summary of your campaign ROI every Monday</p>
                                </div>
                                <Checkbox
                                    checked={notifications}
                                    onCheckedChange={(checked) => setNotifications(!!checked)}
                                />
                            </div>
                        </CardContent>
                    </Card>

<<<<<<< HEAD
                    {/* Advanced Integrations */}
                    <EmailNotificationPanel />
                    <WebhookIntegrationPanel />
=======
                    {/* API & Webhooks */}
                    <Card>
                        <CardHeader>
                            <CardTitle>Webhooks</CardTitle>
                            <CardDescription>Connect BharatMarket AI to your existing CRM or POS</CardDescription>
                        </CardHeader>
                        <CardContent className="space-y-4">
                            <div className="grid gap-2">
                                <Label htmlFor="webhook-url">Endpoint URL</Label>
                                <Input
                                    id="webhook-url"
                                    placeholder="https://your-api.com/webhooks"
                                    value={webhookUrl}
                                    onChange={(e) => setWebhookUrl(e.target.value)}
                                />
                                <p className="text-[10px] text-muted-foreground">
                                    We'll send a POST request whenever a new campaign is generated or optimized.
                                </p>
                            </div>
                        </CardContent>
                    </Card>
>>>>>>> origin/main
                </div>
            </div>
        </div>
    );
}
