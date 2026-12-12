import type { Metadata } from "next";
import "@fontsource/unbounded/400.css";
import "@fontsource/unbounded/500.css";
import "@fontsource/unbounded/600.css";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/600.css";
import { APP_VERSION, SITE_COPY } from "@/data/suite";
import "./globals.css";

export const metadata: Metadata = {
  title: SITE_COPY.en.meta.title,
  description: SITE_COPY.en.meta.description,
  openGraph: {
    title: `RobloxMacroSuite ${APP_VERSION} — Calm Obsidian Utility`,
    description: SITE_COPY.en.meta.description,
    type: "website",
    locale: "en_US",
  },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full flex flex-col bg-sunken text-ink-primary">
        {children}
      </body>
    </html>
  );
}
