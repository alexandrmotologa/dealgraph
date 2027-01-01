import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Lora } from "next/font/google";
import "./globals.css";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { NavBar } from "@/components/NavBar";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const lora = Lora({
  subsets: ["latin"],
  variable: "--font-lora",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "dealgraph | B2B Deal-Desk & Give-Get Negotiation Studio",
  description:
    "Parse buyer discount and Net-90 pushback emails, compute exact integer-cent margin and working-capital cost, generate reciprocal Give-Get counter-offers, and enforce VP approval gates.",
  openGraph: {
    title: "dealgraph | B2B Deal-Desk & Give-Get Negotiation Studio",
    description:
      "Exact integer-cent B2B margin guardrails, working-capital cashflow modeling, reciprocal Give-Get counter-offers, and HITL VP approval gates.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${lora.variable} ${jetbrainsMono.variable}`}
    >
      <body className="min-h-screen bg-[#f8f7f4] text-[#0f172a]">
        <NavBar />
        <main className="mx-auto w-full max-w-[1360px] px-4 py-6 sm:px-6 lg:px-8">
          <ErrorBoundary>{children}</ErrorBoundary>
        </main>
        <footer className="no-print mt-10 border-t border-[#e2dfd7] bg-[#f8f7f4]">
          <div className="mx-auto flex w-full max-w-[1360px] flex-col gap-2 px-4 py-5 text-xs text-[#475569] sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
            <p className="m-0">
              dealgraph commercial desk uses exact integer-cent arithmetic and deterministic policy gates.
            </p>
            <p className="m-0 font-mono dg-tabular">EUR / USD / GBP · Zero float drift</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
