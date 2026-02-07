import { UserButton } from "@clerk/nextjs";
import { MobileSidebar } from "./sidebar";

export function TopNav() {
    return (
        <div className="flex items-center p-4 border-b">
            <MobileSidebar />
            <div className="flex w-full justify-end">
                <UserButton afterSignOutUrl="/" />
            </div>
        </div>
    );
}
