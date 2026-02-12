"use client";

import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../ui/table";

interface RecentCampaignsTableProps {
    campaigns: any[];
}

export function RecentCampaignsTable({ campaigns }: RecentCampaignsTableProps) {
    return (
        <Card>
            <CardHeader>
                <CardTitle>Recent Campaigns</CardTitle>
                <CardDescription>Latest generated marketing assets</CardDescription>
            </CardHeader>
            <CardContent>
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
                        {campaigns.length > 0 ? (
                            campaigns.slice(0, 5).map((item: any) => (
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
            </CardContent>
        </Card>
    );
}
