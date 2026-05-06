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
import { EmailNotificationPanel } from "src/components/notifications/email-notification-panel";
import { WebhookIntegrationPanel } from "src/components/integrations/webhook-integration-panel";

export default function SettingsPage() {
    const { isLoaded: authLoaded } = useAuth();
    const { user, isLoaded: userLoaded } = useUser();
    const [saving, setSaving] = useState(false);
    const [saved, setSaved] = useState(false);
    const [theme, setTheme] = useState<"light" | "dark">(() => {
        if (typeof window !== "undefined") {
            const savedTheme = localStorage.getItem("theme") as "light" | "dark";
            if (savedTheme) return savedTheme;
            if (window.matchMedia("(prefers-color-scheme: dark)").matches) return "dark";
        }
        return "light";
    });
    const [activeTab, setActiveTab] = useState<"profile" | "business" | "localization" | "integrations" | "security">("profile");

    // Form state - initialized with empty but will be populated by key change
    const [businessName, setBusinessName] = useState("");
    const [city, setCity] = useState("mumbai");
    const [businessType, setBusinessType] = useState("retail");
    const [notifications, setNotifications] = useState(true);

    // Populate business name when user loads
    useEffect(() => {
        if (user) {
            const name = user.publicMetadata?.businessName as string || (user.firstName ? user.firstName + "'s Business" : "My Business");
            // eslint-disable-next-line react-hooks/set-state-in-effect
            setBusinessName(name);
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
        <div className="p-8 max-w-4xl mx-auto" key={user?.id}>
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
                    <Button
                        variant="ghost"
                        className={`w-full justify-start gap-2 ${activeTab === 'profile' ? 'bg-muted/50' : ''}`}
                        onClick={() => setActiveTab('profile')}
                    >
                        <User className="h-4 w-4" />
                        Profile
                    </Button>
                    <Button
                        variant="ghost"
                        className={`w-full justify-start gap-2 ${activeTab === 'business' ? 'bg-muted/50' : ''}`}
                        onClick={() => setActiveTab('business')}
                    >
                        <Building2 className="h-4 w-4" />
                        Business Info
                    </Button>
                    <Button
                        variant="ghost"
                        className={`w-full justify-start gap-2 ${activeTab === 'localization' ? 'bg-muted/50' : ''}`}
                        onClick={() => setActiveTab('localization')}
                    >
                        <Globe className="h-4 w-4" />
                        Localization
                    </Button>
                    <Button
                        variant="ghost"
                        className={`w-full justify-start gap-2 ${activeTab === 'integrations' ? 'bg-muted/50' : ''}`}
                        onClick={() => setActiveTab('integrations')}
                    >
                        <Webhook className="h-4 w-4" />
                        Integrations
                    </Button>
                    <Button
                        variant="ghost"
                        className={`w-full justify-start gap-2 text-destructive hover:text-destructive hover:bg-destructive/10 ${activeTab === 'security' ? 'bg-destructive/10' : ''}`}
                        onClick={() => setActiveTab('security')}
                    >
                        <Shield className="h-4 w-4" />
                        Security
                    </Button>
                </div>

                {/* Main Settings Area */}
                <div className="md:col-span-2 space-y-6">
                    {activeTab === 'profile' && (
                        <>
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
                                    <CardTitle>Personal Profile</CardTitle>
                                    <CardDescription>Your account information</CardDescription>
                                </CardHeader>
                                <CardContent className="space-y-4">
                                    <div className="grid gap-2">
                                        <Label>Email</Label>
                                        <Input value={user?.primaryEmailAddress?.emailAddress || ''} disabled />
                                    </div>
                                    <div className="grid gap-2">
                                        <Label>Name</Label>
                                        <Input value={user?.fullName || ''} disabled />
                                    </div>
                                </CardContent>
                            </Card>
                        </>
                    )}

                    {activeTab === 'business' && (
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
                    )}

                    {activeTab === 'localization' && (
                        <Card>
                            <CardHeader>
                                <CardTitle>Localization Settings</CardTitle>
                                <CardDescription>Configure regional preferences for your business</CardDescription>
                            </CardHeader>
                            <CardContent className="space-y-4">
                                <div className="grid gap-2">
                                    <Label>Language</Label>
                                    <Select defaultValue="en">
                                        <SelectTrigger>
                                            <SelectValue />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="en">English</SelectItem>
                                            <SelectItem value="hi">Hindi</SelectItem>
                                            <SelectItem value="mr">Marathi</SelectItem>
                                            <SelectItem value="gu">Gujarati</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>
                                <div className="grid gap-2">
                                    <Label>Currency</Label>
                                    <Select defaultValue="inr">
                                        <SelectTrigger>
                                            <SelectValue />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="inr">Indian Rupee (₹)</SelectItem>
                                            <SelectItem value="usd">US Dollar ($)</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>
                                <div className="grid gap-2">
                                    <Label>Time Zone</Label>
                                    <Select defaultValue="ist">
                                        <SelectTrigger>
                                            <SelectValue />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="ist">India Standard Time (IST)</SelectItem>
                                            <SelectItem value="gmt">GMT</SelectItem>
                                            <SelectItem value="est">Eastern Time (EST)</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>
                            </CardContent>
                        </Card>
                    )}

                    {activeTab === 'integrations' && (
                        <>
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

                            {/* Advanced Integrations */}
                            <EmailNotificationPanel />
                            <WebhookIntegrationPanel />
                        </>
                    )}

                    {activeTab === 'security' && (
                        <Card>
                            <CardHeader>
                                <CardTitle>Security Settings</CardTitle>
                                <CardDescription>Manage your account security and privacy</CardDescription>
                            </CardHeader>
                            <CardContent className="space-y-4">
                                <div className="flex items-center justify-between">
                                    <div className="space-y-0.5">
                                        <Label>Two-Factor Authentication</Label>
                                        <p className="text-xs text-muted-foreground">Add an extra layer of security to your account</p>
                                    </div>
                                    <Button variant="outline" size="sm">Enable</Button>
                                </div>
                                <div className="flex items-center justify-between">
                                    <div className="space-y-0.5">
                                        <Label>Change Password</Label>
                                        <p className="text-xs text-muted-foreground">Update your account password</p>
                                    </div>
                                    <Button variant="outline" size="sm">Update</Button>
                                </div>
                                <div className="flex items-center justify-between">
                                    <div className="space-y-0.5">
                                        <Label>Active Sessions</Label>
                                        <p className="text-xs text-muted-foreground">Manage your active login sessions</p>
                                    </div>
                                    <Button variant="outline" size="sm">View</Button>
                                </div>
                                <div className="flex items-center justify-between pt-4 border-t">
                                    <div className="space-y-0.5">
                                        <Label className="text-destructive">Delete Account</Label>
                                        <p className="text-xs text-muted-foreground">Permanently delete your account and all data</p>
                                    </div>
                                    <Button variant="destructive" size="sm">Delete</Button>
                                </div>
                            </CardContent>
                        </Card>
                    )}
                </div>
            </div>
        </div>
    );
}
