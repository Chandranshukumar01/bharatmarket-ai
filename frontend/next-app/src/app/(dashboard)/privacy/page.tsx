"use client";

import { useState, useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Card, CardHeader, CardTitle, CardContent, CardDescription } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { 
  Shield, 
  FileText, 
  MessageSquare, 
  Download, 
  Loader2, 
  AlertCircle,
  CheckCircle2,
  Clock,
  AlertTriangle
} from "lucide-react";

// Types
interface ConsentStatus {
  marketing: boolean;
  analytics: boolean;
  profiling: boolean;
}

interface DSARRequest {
  request_id: string;
  request_type: string;
  status: "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";
  created_at: string;
  estimated_completion: string;
  download_url?: string;
}

interface Grievance {
  ticket_id: string;
  subject: string;
  status: "OPEN" | "IN_PROGRESS" | "RESOLVED";
  created_at: string;
}

export default function PrivacyPage() {
  const { getToken } = useAuth();
  const [activeTab, setActiveTab] = useState("consent");
  
  // Consent tab state
  const [consents, setConsents] = useState<ConsentStatus | null>(null);
  const [consentLoading, setConsentLoading] = useState(true);
  const [consentError, setConsentError] = useState<string | null>(null);
  const [updatingConsent, setUpdatingConsent] = useState<string | null>(null);
  
  // DSAR tab state
  const [dsars, setDsars] = useState<DSARRequest[]>([]);
  const [dsarLoading, setDsarLoading] = useState(true);
  const [dsarError, setDsarError] = useState<string | null>(null);
  const [dsarForm, setDsarForm] = useState({ request_type: "", reason: "" });
  const [submittingDsar, setSubmittingDsar] = useState(false);
  const [pollingDsar, setPollingDsar] = useState<string | null>(null);
  
  // Grievance tab state
  const [grievances, setGrievances] = useState<Grievance[]>([]);
  const [grievanceLoading, setGrievanceLoading] = useState(true);
  const [grievanceError, setGrievanceError] = useState<string | null>(null);
  const [grievanceForm, setGrievanceForm] = useState({ subject: "", description: "", category: "" });
  const [submittingGrievance, setSubmittingGrievance] = useState(false);

  // Fetch consent status
  const fetchConsents = async () => {
    setConsentLoading(true);
    setConsentError(null);
    try {
      const token = await getToken();
      const res = await fetch("/api/v1/privacy/consent", {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setConsents(data.consents);
    } catch (err: any) {
      setConsentError(err.message);
    } finally {
      setConsentLoading(false);
    }
  };

  // Update consent
  const updateConsent = async (purpose: string, grant: boolean) => {
    setUpdatingConsent(purpose);
    try {
      const token = await getToken();
      const endpoint = grant ? "/api/v1/privacy/consent/grant" : "/api/v1/privacy/consent/withdraw";
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { 
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ purpose, user_id: "me" }) // Backend extracts from JWT
      });
      if (!res.ok) throw new Error(await res.text());
      await fetchConsents();
    } catch (err: any) {
      setConsentError(err.message);
    } finally {
      setUpdatingConsent(null);
    }
  };

  // Fetch DSARs
  const fetchDsars = async () => {
    setDsarLoading(true);
    setDsarError(null);
    try {
      const token = await getToken();
      const res = await fetch("/api/v1/privacy/dsar", {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setDsars(data.dsars || []);
    } catch (err: any) {
      setDsarError(err.message);
    } finally {
      setDsarLoading(false);
    }
  };

  // Submit DSAR
  const submitDsar = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingDsar(true);
    try {
      const token = await getToken();
      const res = await fetch("/api/v1/privacy/dsar", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify(dsarForm)
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setDsarForm({ request_type: "", reason: "" });
      await fetchDsars();
      // Start polling if pending
      if (data.status === "PENDING") {
        setPollingDsar(data.request_id);
      }
    } catch (err: any) {
      setDsarError(err.message);
    } finally {
      setSubmittingDsar(false);
    }
  };

  // Poll DSAR status
  useEffect(() => {
    if (!pollingDsar) return;
    const poll = async () => {
      try {
        const token = await getToken();
        const res = await fetch(`/api/v1/privacy/dsar/${pollingDsar}`, {
          headers: { Authorization: `Bearer ${token}` }
        });
        if (res.ok) {
          const data = await res.json();
          if (["COMPLETED", "FAILED"].includes(data.status)) {
            setPollingDsar(null);
            await fetchDsars();
          }
        }
      } catch (err) {
        console.error("Poll error:", err);
      }
    };
    poll();
    const interval = setInterval(poll, 5000);
    return () => clearInterval(interval);
  }, [pollingDsar, getToken]);

  // Fetch grievances
  const fetchGrievances = async () => {
    setGrievanceLoading(true);
    setGrievanceError(null);
    try {
      const token = await getToken();
      const res = await fetch("/api/v1/privacy/grievance", {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setGrievances(data.grievances || []);
    } catch (err: any) {
      setGrievanceError(err.message);
    } finally {
      setGrievanceLoading(false);
    }
  };

  // Submit grievance
  const submitGrievance = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingGrievance(true);
    try {
      const token = await getToken();
      const res = await fetch("/api/v1/privacy/grievance/file", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          user_id: "me",
          contact_email: "",
          ...grievanceForm
        })
      });
      if (!res.ok) throw new Error(await res.text());
      setGrievanceForm({ subject: "", description: "", category: "" });
      await fetchGrievances();
    } catch (err: any) {
      setGrievanceError(err.message);
    } finally {
      setSubmittingGrievance(false);
    }
  };

  // Initial load
  useEffect(() => {
    fetchConsents();
    fetchDsars();
    fetchGrievances();
  }, []);

  // Status badge helper
  const getStatusBadge = (status: string) => {
    const variants: Record<string, { variant: any; icon: any }> = {
      OPEN: { variant: "destructive", icon: AlertCircle },
      IN_PROGRESS: { variant: "warning", icon: Clock },
      RESOLVED: { variant: "success", icon: CheckCircle2 },
      PENDING: { variant: "secondary", icon: Clock },
      PROCESSING: { variant: "warning", icon: Loader2 },
      COMPLETED: { variant: "success", icon: CheckCircle2 },
      FAILED: { variant: "destructive", icon: AlertTriangle }
    };
    const config = variants[status] || { variant: "secondary", icon: Clock };
    const Icon = config.icon;
    return (
      <Badge variant={config.variant} className="flex items-center gap-1">
        <Icon className="h-3 w-3" />
        {status.replace("_", " ")}
      </Badge>
    );
  };

  return (
    <div className="container mx-auto py-8 max-w-4xl">
      <div className="mb-8">
        <h1 className="text-3xl font-bold flex items-center gap-2">
          <Shield className="h-8 w-8 text-primary" />
          Privacy Center
        </h1>
        <p className="text-muted-foreground mt-2">
          Manage your data rights under India&apos;s Digital Personal Data Protection Act (DPDPA) 2023
        </p>
        <Badge variant="outline" className="mt-2">
          <CheckCircle2 className="h-3 w-3 mr-1 text-green-500" />
          DPDPA 2023 Compliant
        </Badge>
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="consent" className="flex items-center gap-2">
            <Shield className="h-4 w-4" />
            My Consent
          </TabsTrigger>
          <TabsTrigger value="dsar" className="flex items-center gap-2">
            <FileText className="h-4 w-4" />
            Data Rights
          </TabsTrigger>
          <TabsTrigger value="grievance" className="flex items-center gap-2">
            <MessageSquare className="h-4 w-4" />
            Grievances
          </TabsTrigger>
        </TabsList>

        {/* Consent Tab */}
        <TabsContent value="consent">
          <Card>
            <CardHeader>
              <CardTitle>Consent Preferences</CardTitle>
              <CardDescription>
                Manage how we use your personal data. You can withdraw consent at any time.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {consentLoading ? (
                <div className="space-y-4">
                  <Skeleton className="h-12 w-full" />
                  <Skeleton className="h-12 w-full" />
                  <Skeleton className="h-12 w-full" />
                </div>
              ) : consentError ? (
                <Alert variant="destructive">
                  <AlertCircle className="h-4 w-4" />
                  <AlertDescription>{consentError}</AlertDescription>
                </Alert>
              ) : (
                <>
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-medium">Marketing</h4>
                      <p className="text-sm text-muted-foreground">
                        Receive promotional offers and campaign suggestions
                      </p>
                    </div>
                    <Switch
                      checked={consents?.marketing || false}
                      onCheckedChange={(checked) => updateConsent("marketing", checked)}
                      disabled={updatingConsent === "marketing"}
                    />
                  </div>
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-medium">Analytics</h4>
                      <p className="text-sm text-muted-foreground">
                        Help us improve by sharing usage analytics
                      </p>
                    </div>
                    <Switch
                      checked={consents?.analytics || false}
                      onCheckedChange={(checked) => updateConsent("analytics", checked)}
                      disabled={updatingConsent === "analytics"}
                    />
                  </div>
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-medium">Profiling</h4>
                      <p className="text-sm text-muted-foreground">
                        Personalized recommendations based on your data
                      </p>
                    </div>
                    <Switch
                      checked={consents?.profiling || false}
                      onCheckedChange={(checked) => updateConsent("profiling", checked)}
                      disabled={updatingConsent === "profiling"}
                    />
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* DSAR Tab */}
        <TabsContent value="dsar">
          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Request Your Data</CardTitle>
                <CardDescription>
                  Submit requests to access, delete, correct, or port your data. 
                  We will process your request within 30 days as per DPDPA requirements.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={submitDsar} className="space-y-4">
                  <Select
                    value={dsarForm.request_type}
                    onValueChange={(value) => setDsarForm({ ...dsarForm, request_type: value })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Select request type" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="access">Access - Get a copy of my data</SelectItem>
                      <SelectItem value="erasure">Delete - Request data deletion</SelectItem>
                      <SelectItem value="correction">Correct - Update incorrect data</SelectItem>
                      <SelectItem value="port">Port - Export data in portable format</SelectItem>
                    </SelectContent>
                  </Select>
                  <Textarea
                    placeholder="Reason for request (optional)"
                    value={dsarForm.reason}
                    onChange={(e) => setDsarForm({ ...dsarForm, reason: e.target.value })}
                  />
                  <Button type="submit" disabled={!dsarForm.request_type || submittingDsar}>
                    {submittingDsar && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                    Submit Request
                  </Button>
                </form>
                {dsarError && (
                  <Alert variant="destructive" className="mt-4">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>{dsarError}</AlertDescription>
                  </Alert>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Your Requests</CardTitle>
              </CardHeader>
              <CardContent>
                {dsarLoading ? (
                  <div className="space-y-2">
                    <Skeleton className="h-16 w-full" />
                    <Skeleton className="h-16 w-full" />
                  </div>
                ) : dsars.length === 0 ? (
                  <p className="text-muted-foreground text-center py-8">
                    No data requests submitted yet
                  </p>
                ) : (
                  <div className="space-y-4">
                    {dsars.map((dsar) => (
                      <div key={dsar.request_id} className="flex items-center justify-between p-4 border rounded-lg">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-medium capitalize">{dsar.request_type}</span>
                            {getStatusBadge(dsar.status)}
                            {pollingDsar === dsar.request_id && (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            )}
                          </div>
                          <p className="text-sm text-muted-foreground">
                            Submitted: {new Date(dsar.created_at).toLocaleDateString()}
                          </p>
                          <p className="text-sm text-muted-foreground">
                            Expected by: {new Date(dsar.estimated_completion).toLocaleDateString()}
                          </p>
                        </div>
                        {dsar.download_url && dsar.status === "COMPLETED" && (
                          <Button variant="outline" size="sm" asChild>
                            <a href={dsar.download_url} download>
                              <Download className="mr-2 h-4 w-4" />
                              Download
                            </a>
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Grievance Tab */}
        <TabsContent value="grievance">
          <div className="space-y-6">
            {/* Rule 14(3): Published Grievance Timeline */}
            <Card className="border-blue-500/20 bg-blue-500/5">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Clock className="h-5 w-5 text-blue-500" />
                  Grievance Redressal Timeline
                </CardTitle>
                <CardDescription>
                  DPDP Rules 2025 Rule 14(3) - Published timeline for addressing grievances
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div className="p-4 border rounded-lg">
                    <div className="text-2xl font-bold text-blue-600">24h</div>
                    <div className="text-sm text-muted-foreground">Acknowledgment</div>
                  </div>
                  <div className="p-4 border rounded-lg">
                    <div className="text-2xl font-bold text-blue-600">7 days</div>
                    <div className="text-sm text-muted-foreground">Initial Response</div>
                  </div>
                  <div className="p-4 border rounded-lg">
                    <div className="text-2xl font-bold text-blue-600">30 days</div>
                    <div className="text-sm text-muted-foreground">Resolution (DPDPA Section 12(4))</div>
                  </div>
                </div>
                <div className="mt-4 text-sm text-muted-foreground">
                  <p className="font-medium">Technical Measures:</p>
                  <p>Automated ticketing system with SLA tracking. Daily cron jobs flag tickets nearing SLA breach. Escalation to DPO after 21 days.</p>
                  <p className="mt-2 text-xs">Last updated: {new Date().toLocaleDateString()}</p>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>File a Grievance</CardTitle>
                <CardDescription>
                  Submit a complaint about data handling. Our Data Protection Officer will respond within 30 days.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={submitGrievance} className="space-y-4">
                  <Input
                    placeholder="Subject"
                    value={grievanceForm.subject}
                    onChange={(e) => setGrievanceForm({ ...grievanceForm, subject: e.target.value })}
                    required
                  />
                  <Select
                    value={grievanceForm.category}
                    onValueChange={(value) => setGrievanceForm({ ...grievanceForm, category: value })}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Select category" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="DATA_BREACH">Data Breach Concern</SelectItem>
                      <SelectItem value="CONSENT_ISSUE">Consent Related</SelectItem>
                      <SelectItem value="ACCESS_DENIED">Access Request Denied</SelectItem>
                      <SelectItem value="DATA_ACCURACY">Data Accuracy Issue</SelectItem>
                      <SelectItem value="OTHER">Other</SelectItem>
                    </SelectContent>
                  </Select>
                  <Textarea
                    placeholder="Describe your grievance in detail"
                    value={grievanceForm.description}
                    onChange={(e) => setGrievanceForm({ ...grievanceForm, description: e.target.value })}
                    required
                    rows={4}
                  />
                  <Button type="submit" disabled={submittingGrievance}>
                    {submittingGrievance && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                    Submit Grievance
                  </Button>
                </form>
                {grievanceError && (
                  <Alert variant="destructive" className="mt-4">
                    <AlertCircle className="h-4 w-4" />
                    <AlertDescription>{grievanceError}</AlertDescription>
                  </Alert>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Your Grievances</CardTitle>
              </CardHeader>
              <CardContent>
                {grievanceLoading ? (
                  <div className="space-y-2">
                    <Skeleton className="h-16 w-full" />
                    <Skeleton className="h-16 w-full" />
                  </div>
                ) : grievances.length === 0 ? (
                  <p className="text-muted-foreground text-center py-8">
                    No grievances filed yet
                  </p>
                ) : (
                  <div className="space-y-4">
                    {grievances.map((g) => (
                      <div key={g.ticket_id} className="p-4 border rounded-lg">
                        <div className="flex items-center justify-between">
                          <span className="font-medium">{g.subject}</span>
                          {getStatusBadge(g.status)}
                        </div>
                        <p className="text-sm text-muted-foreground">
                          Ticket ID: {g.ticket_id} • Filed: {new Date(g.created_at).toLocaleDateString()}
                        </p>
                        <p className="text-sm mt-2">
                          Expected resolution: {new Date(new Date(g.created_at).setDate(new Date(g.created_at).getDate() + 30)).toLocaleDateString()}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
