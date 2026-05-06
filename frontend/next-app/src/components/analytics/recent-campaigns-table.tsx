"use client";

import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../ui/card";
import { Badge } from "../ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../ui/table";
import { MapPin, Calendar, Store, Globe, TrendingUp } from "lucide-react";

interface CampaignItem {
    id: string;
    city: string;
    expected_roi: number;
    festival: string;
    business_type: string;
    language: string;
}

interface RecentCampaignsTableProps {
    campaigns: CampaignItem[];
}

// Mobile card component for individual campaign
function CampaignCard({ campaign }: { campaign: CampaignItem }) {
    return (
        <Card className="md:hidden">
            <CardContent className="p-4">
                <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center gap-2">
                        <MapPin className="h-4 w-4 text-muted-foreground" />
                        <span className="font-medium capitalize">{campaign.city}</span>
                    </div>
                    <Badge variant="secondary" className="text-xs">
                        {campaign.expected_roi}x ROI
                    </Badge>
                </div>

                <div className="space-y-2 text-sm">
                    <div className="flex items-center gap-2">
                        <Calendar className="h-4 w-4 text-muted-foreground" />
                        <span className="capitalize">{campaign.festival?.replace(/_/g, " ")}</span>
                    </div>
                    <div className="flex items-center gap-2">
                        <Store className="h-4 w-4 text-muted-foreground" />
                        <span className="capitalize">{campaign.business_type}</span>
                    </div>
                    <div className="flex items-center gap-2">
                        <Globe className="h-4 w-4 text-muted-foreground" />
                        <span className="capitalize">{campaign.language}</span>
                    </div>
                </div>
            </CardContent>
        </Card>
    );
}

export function RecentCampaignsTable({ campaigns }: RecentCampaignsTableProps) {
    const hasCampaigns = campaigns.length > 0;

    return (
        <Card>
            <CardHeader>
                <CardTitle>Recent Campaigns</CardTitle>
                <CardDescription>Latest generated marketing assets</CardDescription>
            </CardHeader>
            <CardContent>
                {/* Mobile Card View */}
                <div className="flex flex-col gap-3 md:hidden">
                    {hasCampaigns ? (
                        campaigns.slice(0, 5).map((item) => (
                            <CampaignCard key={item.id} campaign={item} />
                        ))
                    ) : (
                        <div className="text-center text-muted-foreground py-8 border-2 border-dashed rounded-lg">
                            <TrendingUp className="h-8 w-8 mx-auto mb-2 opacity-30" />
                            <p>No campaigns generated yet.</p>
                            <p className="text-xs mt-1">Create your first campaign to see data here</p>
                        </div>
                    )}
                </div>

                {/* Desktop Table View */}
                <div className="hidden md:block overflow-x-auto">
                    <Table>
                        <TableHeader>
                            <TableRow>
                                <TableHead>City</TableHead>
                                <TableHead>Festival</TableHead>
                                <TableHead>Type</TableHead>
                                <TableHead>Language</TableHead>
                                <TableHead className="text-right">ROI</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {hasCampaigns ? (
                                campaigns.slice(0, 5).map((item) => (
                                    <TableRow key={item.id}>
                                        <TableCell className="font-medium capitalize">{item.city}</TableCell>
                                        <TableCell className="capitalize">{item.festival?.replace(/_/g, " ")}</TableCell>
                                        <TableCell className="capitalize">{item.business_type}</TableCell>
                                        <TableCell className="capitalize">{item.language}</TableCell>
                                        <TableCell className="text-right">{item.expected_roi}x</TableCell>
                                    </TableRow>
                                ))
                            ) : (
                                <TableRow>
                                    <TableCell colSpan={5} className="text-center text-muted-foreground py-8">
                                        No campaigns generated yet.
                                    </TableCell>
                                </TableRow>
                            )}
                        </TableBody>
                    </Table>
                </div>
            </CardContent>
        </Card>
    );
}
