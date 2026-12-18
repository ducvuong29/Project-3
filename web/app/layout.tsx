import type { Metadata } from "next";
import { Be_Vietnam_Pro, Noto_Serif } from "next/font/google";
import type { ReactNode } from "react";

import { MotionProvider } from "@/components/ui/motion-provider";
import { CITIZEN_HEADER } from "@/lib/strings";

import "./globals.css";

const beVietnamPro = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600"],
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
  title: CITIZEN_HEADER.brand,
  description: CITIZEN_HEADER.tagline,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="vi">
      <body className={`${beVietnamPro.variable} ${notoSerif.variable}`}>
        <MotionProvider>{children}</MotionProvider>
      </body>
    </html>
  );
}
