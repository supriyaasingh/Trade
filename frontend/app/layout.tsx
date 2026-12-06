import type { Metadata } from "next";
import "./globals.css";
import { Shell } from "@/components/Shell";

export const metadata: Metadata = {
  title: "StockMind AI: explainable Indian stock research",
  description: "Discover, analyse, compare and monitor Indian stocks with transparent, explanation-first research.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased font-sans">
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
