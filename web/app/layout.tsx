import type { Metadata } from "next";
import "./globals.css";
import { SessionProvider } from "./providers";

export const metadata: Metadata = {
  title: "MpesaAI — Developer Console",
  description: "AI API access, billed via M-Pesa",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-gray-900 text-gray-100 min-h-screen">
        <SessionProvider>
          <nav className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
            <span className="text-lg font-semibold text-white">MpesaAI</span>
            <div className="flex gap-4 text-sm text-gray-400">
              <a href="/" className="hover:text-white">Dashboard</a>
              <a href="/terms" className="hover:text-white">Terms</a>
              <a href="/refund-policy" className="hover:text-white">Refund Policy</a>
            </div>
          </nav>
          <main className="max-w-4xl mx-auto px-6 py-10">{children}</main>
        </SessionProvider>
      </body>
    </html>
  );
}
