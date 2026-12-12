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
import { SITE_URL, SITE_COPY } from "@/data/suite";
import "./globals.css";

const preview = {
  url: "/social-preview.png",
  width: 1280,
  height: 640,
  alt: "RobloxMacroSuite macro editor with a sample typing profile",
};

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  alternates: { canonical: SITE_URL },
  twitter: {
    card: "summary_large_image",
    title: SITE_COPY.en.meta.title,
    description: SITE_COPY.en.meta.description,
    images: [preview],
  },
  title: SITE_COPY.en.meta.title,
  description: SITE_COPY.en.meta.description,
  openGraph: {
    title: SITE_COPY.en.meta.title,
    url: SITE_URL,
    siteName: "RobloxMacroSuite",
    images: [preview],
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
