"use client";

import { ChangelogSection } from "@/components/ChangelogSection";
import { FeatureShowcase } from "@/components/FeatureShowcase";
import {
  ArrowUpRightIcon,
  DownloadIcon,
  ShieldCheckIcon,
  TerminalWindowIcon,
} from "@/components/Icons";
import { LocaleProvider, useLocale } from "@/context/LocaleContext";
import {
  APP_VERSION,
  VC_REDIST_URL,
  RELEASES_URL,
  REPO_URL,
  SITE_COPY,
} from "@/data/suite";

function LandingContent() {
  const { locale, setLocale } = useLocale();
  const copy = SITE_COPY[locale];

  return (
    <div className="flex min-h-screen flex-col bg-sunken text-ink-primary">
      <a href="#main-content" className="skip-link">
        {copy.skipLink}
      </a>

      {/* Header */}
      <header className="border-b border-[var(--border-subtle)] bg-sunken">
        <div className="mx-auto flex h-14 w-full max-w-[1160px] items-center justify-between gap-3 px-4 sm:px-6">
          <a
            href="#top"
            className="inline-flex min-w-0 items-center gap-2.5 rounded-[var(--radius-control)] py-1 text-sm font-medium text-ink-primary"
          >
            <span
              className="flex size-6 shrink-0 items-center justify-center rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-elevated font-mono text-xs font-semibold text-ink-primary"
              aria-hidden="true"
            >
              R
            </span>
            <span className="truncate font-display text-sm font-medium tracking-[-0.02em]">
              RobloxMacroSuite
            </span>
          </a>

          <nav aria-label={copy.nav.ariaLabel} className="hidden items-center gap-6 md:flex">
            <a
              href="#features"
              className="text-xs font-medium text-ink-secondary transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              {copy.nav.features}
            </a>
            <a
              href="#requirements"
              className="text-xs font-medium text-ink-secondary transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              {copy.nav.requirements}
            </a>
            <a
              href="#changelog"
              className="text-xs font-medium text-ink-secondary transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              {copy.nav.changelog}
            </a>
          </nav>

          <div className="flex shrink-0 items-center gap-2">
            {/* Compact EN | RU Language Switcher */}
            <div
              role="group"
              aria-label={copy.header.langToggleAria}
              className="inline-flex min-h-9 items-center rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas p-0.5 font-mono text-[11px]"
            >
              {(["en", "ru"] as const).map((lang) => {
                const active = locale === lang;
                return (
                  <button
                    key={lang}
                    type="button"
                    onClick={() => setLocale(lang)}
                    aria-pressed={active}
                    className={`rounded-[3px] px-2 py-1 font-semibold uppercase transition-[background-color,color] duration-[110ms] ease-[var(--ease-snap)] ${
                      active
                        ? "bg-elevated text-ink-primary"
                        : "text-ink-muted hover:text-ink-secondary"
                    }`}
                  >
                    {lang.toUpperCase()}
                  </button>
                );
              })}
            </div>

            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-9 items-center gap-1.5 rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink-secondary transition-[border-color,color,background-color] duration-[110ms] ease-[var(--ease-snap)] hover:border-[var(--border-strong)] hover:bg-elevated hover:text-ink-primary sm:px-3"
            >
              <span>GitHub</span>
              <ArrowUpRightIcon className="size-3.5" />
            </a>

            <a
              href={RELEASES_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="hidden min-h-9 items-center gap-1.5 rounded-[var(--radius-control)] bg-[var(--accent-primary)] px-3 py-1.5 font-mono text-xs font-semibold text-[var(--ink-on-accent)] transition-[background-color,transform] duration-[110ms] ease-[var(--ease-snap)] hover:bg-[var(--accent-hover)] active:scale-[0.98] sm:inline-flex"
            >
              <DownloadIcon className="size-3.5" />
              <span>{copy.header.downloadShort}</span>
            </a>
          </div>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="flex-1 outline-none">
        {/* Hero Section */}
        <section
          id="top"
          className="bg-telemetry-grid border-b border-[var(--border-subtle)]"
        >
          <div className="mx-auto w-full max-w-[1160px] px-4 py-16 sm:px-6 lg:py-24">
            <div className="max-w-3xl">
              {/* Version & Architecture Badge */}
              <div className="inline-flex flex-wrap items-center gap-2.5 rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-canvas px-3 py-1.5 font-mono text-xs tabular-nums">
                <span className="inline-flex items-center gap-1.5 text-signal-active">
                  <span
                    className="pulse-dot inline-block size-1.5 rounded-full bg-signal-active"
                    aria-hidden="true"
                  />
                  {APP_VERSION}
                </span>
                <span className="text-ink-muted" aria-hidden="true">
                  /
                </span>
                <span className="text-ink-secondary">{copy.hero.badgeArch}</span>
              </div>

              <h1 className="mt-6 font-display text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-ink-primary sm:text-5xl lg:text-[54px]">
                {copy.hero.title}
              </h1>

              <p className="mt-5 max-w-2xl text-base leading-relaxed text-ink-secondary sm:text-lg">
                {copy.hero.subtitleBefore}
                <span className="text-ink-primary">{copy.hero.subtitleAccent}</span>
                {copy.hero.subtitleMiddle}
                <code className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-elevated px-1.5 py-0.5 font-mono text-[0.88em] text-ink-primary">
                  {copy.hero.subtitleCode}
                </code>
                {copy.hero.subtitleAfter}
              </p>

              {/* Primary CTA + Secondary Link */}
              <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
                <a
                  href={RELEASES_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-12 items-center justify-center gap-2.5 rounded-[var(--radius-control)] bg-[var(--accent-primary)] px-5 py-3 text-sm font-semibold text-[var(--ink-on-accent)] transition-[background-color,transform] duration-[110ms] ease-[var(--ease-snap)] hover:bg-[var(--accent-hover)] active:scale-[0.98]"
                >
                  <DownloadIcon className="size-4" />
                  <span>{copy.hero.ctaDownload}</span>
                </a>

                <a
                  href="#features"
                  className="inline-flex min-h-12 items-center justify-center gap-2 rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-canvas px-5 py-3 text-sm font-medium text-ink-primary transition-[background-color,border-color] duration-[110ms] ease-[var(--ease-snap)] hover:border-[var(--border-active)] hover:bg-elevated"
                >
                  <TerminalWindowIcon className="size-4 text-ink-secondary" />
                  <span>{copy.hero.ctaExplore}</span>
                </a>
              </div>

              <p className="mt-3 font-mono text-xs tabular-nums text-ink-muted">
                {copy.hero.footnote}
              </p>
            </div>

            {/* 4-cell Hardware Telemetry Strip */}
            <dl className="mt-14 grid grid-cols-1 divide-y divide-[var(--border-subtle)] overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
              {copy.hero.telemetry.map((cell, index) => (
                <div
                  key={cell.label}
                  className={`p-4 ${
                    index < 2 ? "sm:border-b sm:border-[var(--border-subtle)] lg:border-b-0" : ""
                  }`}
                >
                  <dt className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-muted">
                    {cell.label}
                  </dt>
                  <dd className="mt-1.5 font-mono text-sm font-medium tabular-nums text-ink-primary">
                    {cell.value}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        {/* Interactive Feature Tabs + 4-Screen App Window Demo */}
        <FeatureShowcase />

        {/* System Requirements + Global Hotkeys + Security Note */}
        <section
          id="requirements"
          aria-labelledby="requirements-heading"
          className="mx-auto w-full max-w-[1160px] border-t border-[var(--border-subtle)] px-4 py-16 sm:px-6 lg:py-24"
        >
          <div className="mb-10 flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
                {copy.requirementsSection.eyebrow}
              </p>
              <h2
                id="requirements-heading"
                className="mt-2 font-display text-2xl font-medium tracking-[-0.025em] text-ink-primary sm:text-3xl"
              >
                {copy.requirementsSection.title}
              </h2>
            </div>
            <p className="max-w-md text-sm leading-relaxed text-ink-secondary">
              {copy.requirementsSection.subtitleBefore}
              <code className="font-mono text-xs text-ink-primary">
                {copy.requirementsSection.subtitleCode}
              </code>
              {copy.requirementsSection.subtitleAfter}
            </p>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Specs Matrix */}
            <div className="overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas lg:col-span-7">
              <div className="border-b border-[var(--border-subtle)] bg-elevated/60 px-5 py-3">
                <h3 className="font-mono text-xs uppercase tracking-[0.08em] text-ink-secondary">
                  {copy.requirementsSection.envHeader}
                </h3>
              </div>
              <dl className="divide-y divide-[var(--border-subtle)]">
                {copy.requirementsSection.requirements.map((row) => (
                  <div
                    key={row.label}
                    className="grid grid-cols-1 gap-1 px-5 py-4 sm:grid-cols-[200px_1fr] sm:gap-4"
                  >
                    <dt className="text-xs font-medium text-ink-secondary">
                      {row.label}
                    </dt>
                    <dd>
                      <div className="font-mono text-sm font-medium tabular-nums text-ink-primary">
                        {row.value}
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                        {row.detail}
                      </p>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Global Hotkeys + SmartScreen Note */}
            <div className="flex flex-col gap-6 lg:col-span-5">
              <div className="overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas">
                <div className="flex items-center justify-between border-b border-[var(--border-subtle)] bg-elevated/60 px-5 py-3">
                  <h3 className="font-mono text-xs uppercase tracking-[0.08em] text-ink-secondary">
                    {copy.requirementsSection.hotkeysHeader}
                  </h3>
                  <span className="font-mono text-[10px] text-ink-muted">
                    {copy.requirementsSection.hotkeysNote}
                  </span>
                </div>
                <ul className="divide-y divide-[var(--border-subtle)]">
                  {copy.requirementsSection.hotkeys.map((item) => (
                    <li
                      key={item.key}
                      className="flex items-center justify-between gap-4 px-5 py-3 text-xs"
                    >
                      <span className="text-ink-secondary">{item.action}</span>
                      <kbd className="min-w-10 rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-elevated px-2 py-1 text-center font-mono text-[11px] font-medium tabular-nums text-ink-primary">
                        {item.key}
                      </kbd>
                    </li>
                  ))}
                </ul>
              </div>

              <aside className="rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas p-5">
                <div className="flex items-center gap-2 text-signal-active">
                  <ShieldCheckIcon className="size-4" />
                  <h3 className="font-mono text-xs uppercase tracking-[0.08em]">
                    {copy.requirementsSection.smartscreenTitle}
                  </h3>
                </div>
                <a href={VC_REDIST_URL} className="mt-3 block text-sm underline underline-offset-4">
                  {copy.requirementsSection.runtimeLink}
                </a>
                <p className="mt-2.5 text-sm leading-relaxed wrap-anywhere text-ink-secondary">
                  {copy.requirementsSection.smartscreenBefore}
                  <span className="text-ink-primary">
                    {copy.requirementsSection.smartscreenAction}
                  </span>
                  {copy.requirementsSection.smartscreenMid}
                  <code className="font-mono text-ink-primary">.exe</code>
                  {copy.requirementsSection.smartscreenAfter}
                </p>
                {[copy.requirementsSection.privacy, copy.requirementsSection.updates].map((text) => (
                  <p key={text} className="mt-3 text-sm leading-relaxed text-ink-secondary">
                    {text}
                  </p>
                ))}
                <a
                  className="mt-3 block text-sm underline underline-offset-4"
                  href="https://en.help.roblox.com/hc/en-us/articles/56300668614548-Third-Party-Programs-and-Your-Roblox-Account"
                >
                  {copy.requirementsSection.rules}
                </a>
              </aside>
            </div>
          </div>
        </section>

        {/* Collapsible Changelog */}
        <ChangelogSection />
      </main>

      {/* Footer */}
      <footer className="border-t border-[var(--border-subtle)] bg-sunken">
        <div className="mx-auto flex w-full max-w-[1160px] flex-col gap-4 px-4 py-8 text-xs text-ink-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="flex flex-col gap-1">
            <span className="font-mono text-ink-secondary">
              {copy.footer.tagline}
            </span>
            <span>{copy.footer.disclaimer}</span>
          </div>

          <div className="flex flex-wrap items-center gap-5 font-mono">
            <a
              href={RELEASES_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              {copy.footer.download}
            </a>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              {copy.footer.github}
            </a>
            <a
              href="#top"
              className="transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              {copy.footer.backToTop}
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}

export function LandingPage() {
  return (
    <LocaleProvider>
      <LandingContent />
    </LocaleProvider>
  );
}
