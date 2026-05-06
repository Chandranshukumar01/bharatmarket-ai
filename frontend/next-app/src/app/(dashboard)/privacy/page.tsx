"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
  CardFooter
} from "src/components/ui/card";
import { Button } from "src/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "src/components/ui/tabs";
import { Badge } from "src/components/ui/badge";
import { Input } from "src/components/ui/input";
import { Label } from "src/components/ui/label";
import { Textarea } from "src/components/ui/textarea";
import {
  ShieldCheck,
  Lock,
  FileText,
  UserRound,
  Download,
  History,
  AlertCircle,
  CheckCircle2,
  Clock,
  Loader2
} from "lucide-react";
import { useAuth } from "@clerk/nextjs";
import { useApiClient, API_ENDPOINTS } from "src/lib/api-client";

interface ConsentStatus {
  [key: string]: boolean;
}

interface DSARRequest {
  id: string;
  request_type: string;
  status: string;
  created_at: string;
  expected_completion_date: string;
}

interface Grievance {
  id: string;
  subject: string;
  status: string;
  category: string;
  created_at: string;
}

export default function PrivacyPage() {
  const { isSignedIn } = useAuth();
  const [activeTab, setActiveTab] = useState("consent");
  const api = useApiClient();

  // Consent tab state
  const [consents, setConsents] = useState<ConsentStatus | null>(null);
  const [consentLoading, setConsentLoading] = useState(true);
  const [consentError, setConsentError] = useState<string | null>(null);
  const [updatingConsent, setUpdatingConsent] = useState<string | null>(null);

  // DSAR tab state
  const [dsars, setDsars] = useState<DSARRequest[]>([]);
  const [dsarLoading, setDsarLoading] = useState(true);
  const [dsarError] = useState<string | null>(null);
  const [dsarForm, setDsarForm] = useState({ request_type: "", reason: "" });
  const [submittingDsar, setSubmittingDsar] = useState(false);
  const [pollingDsar, setPollingDsar] = useState<string | null>(null);

  // Grievance tab state
  const [grievances, setGrievances] = useState<Grievance[]>([]);
  const [grievanceLoading, setGrievanceLoading] = useState(true);
  const [grievanceError] = useState<string | null>(null);
  const [grievanceForm, setGrievanceForm] = useState({ subject: "", description: "", category: "" });
  const [submittingGrievance, setSubmittingGrievance] = useState(false);

  // Fetch consent status
  const fetchConsents = useCallback(async () => {
    if (!isSignedIn) return;
    setConsentLoading(true);
    setConsentError(null);
    try {
      const data = await api.get<{ consents: ConsentStatus }>(API_ENDPOINTS.privacy.consent);
      if (data) {
        setConsents(data.consents);
      }
    } catch (err: unknown) {
      setConsentError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setConsentLoading(false);
    }
  }, [api, isSignedIn]);

  // Update consent
  const updateConsent = async (purpose: string, grant: boolean) => {
    if (!isSignedIn) return;
    setUpdatingConsent(purpose);
    try {
      const endpoint = grant ? API_ENDPOINTS.privacy.consentGrant : API_ENDPOINTS.privacy.consentWithdraw;
      await api.post(endpoint, { purpose, user_id: "me" });
      await fetchConsents();
    } catch (err: unknown) {
      setConsentError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setUpdatingConsent(null);
    }
  };

  // Fetch DSARs
  const fetchDsars = useCallback(async () => {
    if (!isSignedIn) return;
    setDsarLoading(true);
    try {
      const data = await api.get<{ dsars: DSARRequest[] }>(API_ENDPOINTS.privacy.dsar);
      if (data) {
        setDsars(data.dsars || []);
      }
    } catch (err: unknown) {
      console.error("Fetch DSARs failed", err);
    } finally {
      setDsarLoading(false);
    }
  }, [api, isSignedIn]);

  // Submit DSAR
  const submitDsar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isSignedIn) return;
    setSubmittingDsar(true);
    try {
      const data = await api.post<{ id?: string, status?: string }>(API_ENDPOINTS.privacy.dsar, dsarForm);
      setDsarForm({ request_type: "", reason: "" });
      await fetchDsars();
      // Start polling if pending
      if (data && data.id && data.status === "PENDING") {
        setPollingDsar(data.id);
      }
    } catch (err: unknown) {
      console.error("Submit DSAR failed", err);
    } finally {
      setSubmittingDsar(false);
    }
  };

  // Poll DSAR status
  useEffect(() => {
    if (!pollingDsar || !isSignedIn) return;
    const poll = async () => {
      try {
        const data = await api.get<{ status: string }>(API_ENDPOINTS.privacy.dsarPoll(pollingDsar));
        if (data && ["COMPLETED", "FAILED"].includes(data.status)) {
                    setPollingDsar(null);
          await fetchDsars();
        }
      } catch (err) {
        console.error("Poll error:", err);
                setPollingDsar(null);
      }
    };
    poll();
    const interval = setInterval(poll, 5000);
    return () => clearInterval(interval);
  }, [pollingDsar, isSignedIn, api, fetchDsars]);

  // Fetch grievances
  const fetchGrievances = useCallback(async () => {
    if (!isSignedIn) return;
    setGrievanceLoading(true);
    try {
      const data = await api.get<{ grievances: Grievance[] }>(API_ENDPOINTS.privacy.grievance);
      if (data) {
        setGrievances(data.grievances || []);
      }
    } catch (err: unknown) {
       console.error("Fetch grievances failed", err);
    } finally {
      setGrievanceLoading(false);
    }
  }, [api, isSignedIn]);

  // Submit grievance
  const submitGrievance = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isSignedIn) return;
    setSubmittingGrievance(true);
    try {
      await api.post(API_ENDPOINTS.privacy.grievanceFile, {
        user_id: "me",
        contact_email: "",
        ...grievanceForm
      });
      setGrievanceForm({ subject: "", description: "", category: "" });
      await fetchGrievances();
    } catch (err: unknown) {
       console.error("Submit grievance failed", err);
    } finally {
      setSubmittingGrievance(false);
    }
  };

  // Initial load
  useEffect(() => {
    if (isSignedIn) {
      fetchConsents();
      fetchDsars();
      fetchGrievances();
    }
  }, [isSignedIn, fetchConsents, fetchDsars, fetchGrievances]);

  // Status badge helper
  const getStatusBadge = (status: string) => {
    const variants: Record<string, { variant: "destructive" | "default" | "secondary" | "outline"; icon: typeof AlertCircle }> = {
      OPEN: { variant: "destructive", icon: AlertCircle },
      IN_PROGRESS: { variant: "default", icon: Clock },
      COMPLETED: { variant: "secondary", icon: CheckCircle2 },
      RESOLVED: { variant: "secondary", icon: CheckCircle2 },
      FAILED: { variant: "outline", icon: AlertCircle },
      PENDING: { variant: "outline", icon: Clock },
    };
    const config = variants[status] || { variant: "outline", icon: Clock };
    const Icon = config.icon;
    return (
      <Badge variant={config.variant} className="flex items-center gap-1">
        <Icon className="h-3 w-3" />
        {status.replace("_", " ")}
      </Badge>
    );
  };

  return (
    <div className="p-4 md:p-8 max-w-5xl mx-auto space-y-8">
      <div>
        <h2 className="text-3xl font-bold flex items-center gap-3">
          <ShieldCheck className="h-8 w-8 text-indigo-500" />
          Privacy & DPDPA Center
        </h2>
        <p className="text-muted-foreground mt-2">
          Your rights under the Digital Personal Data Protection Act (DPDPA), 2023. Manage consent, access data, and exercise your privacy rights.
        </p>
      </div>

      <Tabs defaultValue="consent" value={activeTab} onValueChange={setActiveTab} className="w-full">
        <TabsList className="grid grid-cols-3 mb-8 h-12">
          <TabsTrigger value="consent" className="flex items-center gap-2">
            <Lock className="h-4 w-4" /> Consent
          </TabsTrigger>
          <TabsTrigger value="rights" className="flex items-center gap-2">
            <UserRound className="h-4 w-4" /> Data Rights
          </TabsTrigger>
          <TabsTrigger value="grievance" className="flex items-center gap-2">
            <FileText className="h-4 w-4" /> Grievance
          </TabsTrigger>
        </TabsList>

        {/* Consent Tab */}
        <TabsContent value="consent" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Manage Data Consent</CardTitle>
              <CardDescription>Withdraw or grant consent for specific data processing activities.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {consentLoading ? (
                <div className="flex justify-center p-8"><Loader2 className="animate-spin h-8 w-8 text-indigo-500" /></div>
              ) : consentError ? (
                <div className="bg-destructive/10 text-destructive p-4 rounded-md flex items-center gap-2">
                  <AlertCircle className="h-4 w-4" /> {consentError}
                </div>
              ) : (
                <div className="space-y-6">
                  {[
                    { key: "marketing", name: "Marketing Communications", desc: "Use your contact data to send personalized campaign alerts and ROI reports." },
                    { key: "analytics", name: "Behavioral Analytics", desc: "Process your platform usage patterns to optimize the AI generation engine." },
                    { key: "retention", name: "Data Retention", desc: "Store your historical campaign data for long-term trend analysis (up to 3 years)." }
                  ].map((p) => (
                    <div key={p.key} className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 p-4 border rounded-lg hover:bg-muted/30 transition-colors">
                      <div className="space-y-1">
                        <p className="font-bold">{p.name}</p>
                        <p className="text-xs text-muted-foreground">{p.desc}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {updatingConsent === p.key ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Button
                            variant={consents?.[p.key] ? "destructive" : "default"}
                            size="sm"
                            onClick={() => updateConsent(p.key, !consents?.[p.key])}
                          >
                            {consents?.[p.key] ? "Withdraw Consent" : "Grant Consent"}
                          </Button>
                        )}
                        <Badge variant={consents?.[p.key] ? "default" : "outline"}>
                          {consents?.[p.key] ? "Granted" : "Withdrawn"}
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Rights Tab (DSAR) */}
        <TabsContent value="rights" className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <Card className="md:col-span-1">
              <CardHeader>
                <CardTitle>Exercise Rights</CardTitle>
                <CardDescription>Request access, correction, or deletion of your data.</CardDescription>
              </CardHeader>
              <form onSubmit={submitDsar}>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label>Request Type</Label>
                    <select
                      className="w-full p-2 border rounded-md text-sm bg-background"
                      value={dsarForm.request_type}
                      onChange={(e) => setDsarForm({...dsarForm, request_type: e.target.value})}
                      required
                    >
                      <option value="">Select a right...</option>
                      <option value="ACCESS">Right to Access</option>
                      <option value="CORRECTION">Right to Correction</option>
                      <option value="ERASURE">Right to Erasure (Delete)</option>
                      <option value="PORTABILITY">Right to Portability</option>
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label>Reason / Details</Label>
                    <Textarea
                      placeholder="Explain your request..."
                      className="h-24 text-sm"
                      value={dsarForm.reason}
                      onChange={(e) => setDsarForm({...dsarForm, reason: e.target.value})}
                      required
                    />
                  </div>
                </CardContent>
                <CardFooter>
                  <Button type="submit" className="w-full" disabled={submittingDsar}>
                    {submittingDsar ? <Loader2 className="animate-spin h-4 w-4 mr-2" /> : <Download className="h-4 w-4 mr-2" />}
                    Submit Request
                  </Button>
                </CardFooter>
              </form>
            </Card>

            <Card className="md:col-span-2">
              <CardHeader>
                <CardTitle>Request History</CardTitle>
                <CardDescription>Tracking status of your active and past requests.</CardDescription>
              </CardHeader>
              <CardContent>
                {dsarLoading ? (
                  <div className="flex justify-center p-8"><Loader2 className="animate-spin h-8 w-8 text-indigo-500" /></div>
                ) : dsars.length === 0 ? (
                  <div className="text-center p-8 border border-dashed rounded-lg">
                    <History className="h-10 w-10 text-muted-foreground mx-auto mb-2 opacity-20" />
                    <p className="text-sm text-muted-foreground">No privacy requests found.</p>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {dsars.map((r) => (
                      <div key={r.id} className="flex justify-between items-center p-4 border rounded-lg">
                        <div className="space-y-1">
                          <p className="font-bold flex items-center gap-2">
                            {r.request_type}
                            <span className="text-[10px] font-normal text-muted-foreground">ID: {r.id.slice(0, 8)}</span>
                          </p>
                          <p className="text-xs text-muted-foreground">Submitted: {new Date(r.created_at).toLocaleDateString()}</p>
                        </div>
                        {getStatusBadge(r.status)}
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Grievance Tab */}
        <TabsContent value="grievance" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Redressal & Support</CardTitle>
              <CardDescription>File a grievance with our Data Protection Officer (DPO) regarding your data.</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                <form onSubmit={submitGrievance} className="space-y-4">
                  <div className="space-y-2">
                    <Label>Subject</Label>
                    <Input
                      placeholder="Brief summary of issue"
                      value={grievanceForm.subject}
                      onChange={(e) => setGrievanceForm({...grievanceForm, subject: e.target.value})}
                      required
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Category</Label>
                    <select
                      className="w-full p-2 border rounded-md text-sm bg-background"
                      value={grievanceForm.category}
                      onChange={(e) => setGrievanceForm({...grievanceForm, category: e.target.value})}
                      required
                    >
                      <option value="">Select category...</option>
                      <option value="CONCENT">Consent Issue</option>
                      <option value="RIGHTS">Rights Not Fulfilled</option>
                      <option value="BREACH">Security Breach Concern</option>
                      <option value="OTHER">Other</option>
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label>Detailed Description</Label>
                    <Textarea
                      placeholder="Describe your concern in detail..."
                      className="h-32 text-sm"
                      value={grievanceForm.description}
                      onChange={(e) => setGrievanceForm({...grievanceForm, description: e.target.value})}
                      required
                    />
                  </div>
                  <Button type="submit" variant="destructive" disabled={submittingGrievance}>
                    {submittingGrievance ? <Loader2 className="animate-spin h-4 w-4 mr-2" /> : <AlertCircle className="h-4 w-4 mr-2" />}
                    File Official Grievance
                  </Button>
                </form>

                <div className="space-y-6 bg-muted/30 p-6 rounded-xl border">
                  <div className="space-y-2">
                    <h4 className="font-bold flex items-center gap-2"><ShieldCheck className="h-4 w-4" /> Compliance Officer</h4>
                    <p className="text-sm text-muted-foreground">BharatMarket AI DPO: <strong>Rahul Mehta</strong></p>
                    <p className="text-sm text-muted-foreground">Email: dpo@bharatmarket-ai.vercel.app</p>
                  </div>
                  <div className="space-y-2">
                    <h4 className="font-bold flex items-center gap-2"><Clock className="h-4 w-4" /> Response Timeline</h4>
                    <p className="text-sm text-muted-foreground">Under DPDPA 2023, we respond to all grievances within <strong>30 days</strong>.</p>
                  </div>
                  <div className="space-y-2">
                    <h4 className="font-bold">Your Grievances</h4>
                    {grievanceLoading ? (
                      <Loader2 className="animate-spin h-4 w-4" />
                    ) : grievances.length === 0 ? (
                      <p className="text-xs text-muted-foreground italic">No active grievances filed.</p>
                    ) : (
                      <div className="space-y-2">
                        {grievances.map(g => (
                          <div key={g.id} className="p-3 bg-background rounded border text-xs flex justify-between items-center">
                            <span>{g.subject}</span>
                            {getStatusBadge(g.status)}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
