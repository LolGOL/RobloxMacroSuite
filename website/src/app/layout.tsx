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
import "./globals.css";

export const metadata: Metadata = {
  title: "RobloxMacroSuite v1.4.1 — Внешняя автоматизация Roblox для Windows",
  description:
    "Лёгкий внешний комплекс для автоматизации Roblox: Anti-AFK, запись макросов с Smooth Bezier, относительные координаты окна, автокликер и VIP-Watchdog через WinAPI SendInput.",
  openGraph: {
    title: "RobloxMacroSuite v1.4.1 — Calm Obsidian Utility",
    description:
      "Anti-AFK, запись макросов, Smooth Bezier и автореконнект без вмешательства в память клиента.",
    type: "website",
    locale: "ru_RU",
  },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ru" className="h-full">
      <body className="min-h-full flex flex-col bg-sunken text-ink-primary">
        {children}
      </body>
    </html>
  );
}
