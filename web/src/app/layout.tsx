import type { Metadata } from "next";
import { IBM_Plex_Sans_Arabic, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Toaster } from "@/components/ui/toaster";

const arabicSans = IBM_Plex_Sans_Arabic({
  variable: "--font-arabic",
  subsets: ["arabic", "latin"],
  weight: ["300", "400", "500", "600", "700"],
  display: "swap",
});

const mono = JetBrains_Mono({
  variable: "--font-mono",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "StarShield — PQ-TLS Advisor | مستشار النشر بعد الكمي",
  description:
    "StarShield: an evidence-based PQ-TLS advisor that turns lab measurements and a structured knowledge base into explainable TLS 1.3 post-quantum deployment recommendations.",
  keywords: [
    "StarShield",
    "PQ-TLS",
    "TLS 1.3",
    "Post-Quantum",
    "ML-KEM",
    "ML-DSA",
    "OQS",
    "Decision Advisor",
  ],
  authors: [{ name: "StarShield Research" }],
  icons: {
    icon: "/starshield-logo.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ar" dir="rtl" suppressHydrationWarning>
      <body
        className={`${arabicSans.variable} ${mono.variable} antialiased bg-background text-foreground`}
      >
        {children}
        <Toaster />
      </body>
    </html>
  );
}
