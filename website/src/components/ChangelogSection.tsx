"use client";

import { useId, useState } from "react";
import { SITE_COPY } from "@/data/suite";
import { useLocale } from "@/context/LocaleContext";

export function ChangelogSection() {
  const headingId = useId();
  const { locale } = useLocale();
  const copy = SITE_COPY[locale].changelogSection;
  const releases = copy.releases;

  const [openVersions, setOpenVersions] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(
      releases.map((release) => [release.version, Boolean(release.defaultOpen)])
    )
  );

  const allExpanded = releases.every((r) => openVersions[r.version]);

  const toggleAll = () => {
    const nextValue = !allExpanded;
    setOpenVersions(
      Object.fromEntries(releases.map((release) => [release.version, nextValue]))
    );
  };

  return (
    <section
      id="changelog"
      aria-labelledby={headingId}
      className="mx-auto w-full max-w-[1160px] border-t border-[var(--border-subtle)] px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
            {copy.eyebrow}
          </p>
          <h2
            id={headingId}
            className="mt-2 font-display text-2xl font-medium tracking-[-0.025em] text-ink-primary sm:text-3xl"
          >
            {copy.title}
          </h2>
        </div>

        <button
          type="button"
          aria-expanded={allExpanded}
          onClick={toggleAll}
          className="inline-flex min-h-9 self-start items-center rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-elevated px-3.5 py-1.5 font-mono text-xs text-ink-primary transition-[background-color,border-color] duration-[110ms] ease-[var(--ease-snap)] hover:border-[var(--border-active)] hover:bg-interactive active:scale-[0.98] sm:self-auto"
        >
          {allExpanded ? copy.collapseAll : copy.expandAll}
        </button>
      </div>

      <div className="divide-y divide-[var(--border-subtle)] overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas">
        {releases.map((release) => {
          const isOpen = Boolean(openVersions[release.version]);

          return (
            <details
              key={release.version}
              open={isOpen}
              onToggle={(event) => {
                const target = event.currentTarget;
                setOpenVersions((prev) =>
                  prev[release.version] === target.open
                    ? prev
                    : { ...prev, [release.version]: target.open }
                );
              }}
              className="changelog-details group"
            >
              {/* No headings inside <summary> per HTML/accessibility spec */}
              <summary className="changelog-summary flex min-h-14 flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3.5 text-sm text-ink-primary transition-[background-color] duration-[110ms] ease-[var(--ease-snap)] hover:bg-elevated/70 sm:px-6">
                <span className="rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-elevated px-2 py-0.5 font-mono text-xs font-medium tabular-nums text-ink-primary">
                  {release.version}
                </span>
                <span className="font-mono text-xs tabular-nums text-ink-muted">
                  {release.date}
                </span>
                <span className="font-medium text-ink-primary">{release.title}</span>
                <span className="ml-auto rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-sunken px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.06em] text-ink-secondary">
                  {release.tag}
                </span>
              </summary>

              <div className="border-t border-[var(--border-subtle)] bg-sunken/70 px-4 py-4 sm:px-6 sm:pl-12">
                <ul className="space-y-2 text-sm leading-relaxed text-ink-secondary">
                  {release.changes.map((item) => (
                    <li key={item} className="flex items-start gap-2.5">
                      <span
                        className="mt-2 inline-block size-1 shrink-0 rounded-full bg-signal-active"
                        aria-hidden="true"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </details>
          );
        })}
      </div>
    </section>
  );
}
