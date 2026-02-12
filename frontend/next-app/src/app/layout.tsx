import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { ClerkProvider } from "@clerk/nextjs";
import { PWALoader } from "../components/pwa-loader";
import { EnhancementLoader } from "../components/enhancement-loader";
import { Toaster } from "../components/ui/toaster";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  display: 'swap',
  variable: '--font-inter',
});

export const metadata: Metadata = {
  title: "BharatMarket AI - Hyperlocal Marketing Engine",
  description: "Cultural Marketing Automation for Indian SMEs",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <ClerkProvider>
      <html lang="en" suppressHydrationWarning>
        <head>
          <script
            dangerouslySetInnerHTML={{
              __html: `
                try {
                  const theme = localStorage.getItem('theme') || 'system';
                  const isDark = theme === 'dark' || (theme === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
                  document.documentElement.classList.toggle('dark', isDark);
                } catch (e) {}
              `,
            }}
          />
        </head>
        <body className={inter.className}>
          {children}
          <PWALoader />
          <EnhancementLoader />
          <Toaster />
        </body>
      </html>
    </ClerkProvider>
  );
}

