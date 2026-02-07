import { HistoryTable } from "../../../../components/campaigns/history-table";

export default function HistoryPage() {
    return (
        <div className="p-8">
            <div className="mb-8">
                <h2 className="text-3xl font-bold">Generation History</h2>
                <p className="text-muted-foreground mt-1">
                    Review and audit all past AI-generated campaign content.
                </p>
            </div>
            <HistoryTable />
        </div>
    );
}
