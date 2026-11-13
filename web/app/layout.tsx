import type { Metadata } from "next";
import { Be_Vietnam_Pro, Noto_Serif } from "next/font/google";
import type { ReactNode } from "react";

import { CITIZEN_HEADER } from "@/lib/strings";

import "./globals.css";

const beVietnamPro = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "600", "700"],
  display: "swap",
  preload: true,
  variable: "--font-be-vietnam-pro",
});

const notoSerif = Noto_Serif({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "600"],
  display: "swap",
  preload: true,
  variable: "--font-noto-serif",
});

export const metadata: Metadata = {
  title: "Vietnamese Legal RAG",
  description: CITIZEN_HEADER.tagline,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body className={`${beVietnamPro.variable} ${notoSerif.variable}`}>
        {children}
      </body>
    </html>
  );
}
