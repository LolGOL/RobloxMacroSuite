"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { SITE_COPY, type FeatureId } from "@/data/suite";
import { useLocale } from "@/context/LocaleContext";
import { AppWindowMockup } from "./AppWindowMockup";
import { CheckIcon } from "./Icons";

export function FeatureShowcase() {
  const baseId = useId();
  const { locale } = useLocale();
  const copy = SITE_COPY[locale].featuresSection;
  const features = copy.features;

  const [activeId, setActiveId] = useState<FeatureId>("anti-afk");

  const tabRefs = useRef<Record<FeatureId, HTMLButtonElement | null>>({
    "anti-afk": null,
    "macro-bezier": null,
    "autoclicker-watchdog": null,
    "settings-hotkeys": null,
  });
  const panelRefs = useRef<Record<FeatureId, HTMLDivElement | null>>({
    "anti-afk": null,
    "macro-bezier": null,
    "autoclicker-watchdog": null,
    "settings-hotkeys": null,
  });
  const panelsHostRef = useRef<HTMLDivElement | null>(null);

  // Sync native hidden="until-found" attribute on inactive tab panels
  useEffect(() => {
    for (const feature of features) {
      const el = panelRefs.current[feature.id];
      if (!el) continue;
      if (feature.id === activeId) {
        el.removeAttribute("hidden");
      } else {
        el.setAttribute("hidden", "until-found");
      }
    }
  }, [activeId, features]);

  // Keep Find-in-page (hidden="until-found") synchronized with selected tab
  useEffect(() => {
    const host = panelsHostRef.current;
    if (!host) return;

    const handleBeforeMatch = (event: Event) => {
      const target = event.target as HTMLElement | null;
      const matchedId = target?.dataset?.featurePanel as FeatureId | undefined;
      if (matchedId) {
        setActiveId(matchedId);
      }
    };

    host.addEventListener("beforematch", handleBeforeMatch);
    return () => host.removeEventListener("beforematch", handleBeforeMatch);
  }, []);

  const selectTab = (id: FeatureId, moveFocus = false) => {
    setActiveId(id);
    if (moveFocus) {
      tabRefs.current[id]?.focus();
    }
  };

  const handleTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const count = features.length;
    let nextIndex: number | null = null;

    if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      nextIndex = (index + 1) % count;
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      nextIndex = (index - 1 + count) % count;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = count - 1;
    }

    if (nextIndex !== null) {
      event.preventDefault();
      selectTab(features[nextIndex].id, true);
    }
  };

  const activeIndex = features.findIndex((f) => f.id === activeId);
  const stepPrev = () => {
    const prevIdx = (activeIndex - 1 + features.length) % features.length;
    selectTab(features[prevIdx].id);
  };
  const stepNext = () => {
    const nextIdx = (activeIndex + 1) % features.length;
    selectTab(features[nextIdx].id);
  };

  return (
    <section
      id="features"
      aria-labelledby={`${baseId}-heading`}
      className="mx-auto w-full max-w-[1160px] px-4 py-16 sm:px-6 lg:py-24"
    >
      <div className="mb-10 flex flex-col gap-3 border-b border-[var(--border-subtle)] pb-6 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
            {copy.eyebrow}
          </p>
          <h2
            id={`${baseId}-heading`}
            className="mt-2 font-display text-2xl font-medium tracking-[-0.025em] text-ink-primary sm:text-3xl"
          >
            {copy.title}
          </h2>
        </div>
        <p className="max-w-md text-sm leading-relaxed text-ink-secondary">
          {copy.subtitle}
        </p>
      </div>

      {/* 5fr / 7fr Asymmetric Grid */}
      <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-12 lg:gap-10">
        {/* Left 5 cols: Accessible Tablist + Active Panel Details */}
        <div className="flex flex-col lg:col-span-5">
          <div
            role="tablist"
            aria-label={copy.tablistAriaLabel}
            className="flex flex-col overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas"
          >
            {features.map((feature, index) => {
              const isSelected = feature.id === activeId;
              const tabId = `${baseId}-tab-${feature.id}`;

              return (
                <button
                  key={feature.id}
                  ref={(el) => {
                    tabRefs.current[feature.id] = el;
                  }}
                  id={tabId}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  tabIndex={isSelected ? 0 : -1}
                  onClick={() => selectTab(feature.id)}
                  onKeyDown={(e) => handleTabKeyDown(e, index)}
                  className={`feature-tab flex min-h-12 w-full items-center justify-between gap-3 border-b border-[var(--border-subtle)] px-4 py-3.5 text-left transition-[background-color,color] duration-[110ms] ease-[var(--ease-snap)] last:border-b-0 ${
                    isSelected
                      ? "bg-elevated text-ink-primary"
                      : "bg-canvas text-ink-secondary hover:bg-elevated/60 hover:text-ink-primary"
                  }`}
                >
                  <span className="flex items-center gap-3">
                    <span className="font-mono text-xs tabular-nums text-ink-muted">
                      0{index + 1}
                    </span>
                    <span className="text-sm font-medium">{feature.tabLabel}</span>
                  </span>
                  <kbd className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-sunken px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-ink-secondary">
                    {feature.hotkey}
                  </kbd>
                </button>
              );
            })}
          </div>

          {/* Tab Panels stacked in same CSS grid cell so hidden="until-found" leaves zero layout gaps */}
          <div ref={panelsHostRef} className="mt-4 grid">
            {features.map((feature) => {
              const isSelected = feature.id === activeId;
              const tabId = `${baseId}-tab-${feature.id}`;

              return (
                <div
                  key={feature.id}
                  ref={(el) => {
                    panelRefs.current[feature.id] = el;
                  }}
                  role="tabpanel"
                  aria-labelledby={tabId}
                  data-feature-panel={feature.id}
                  tabIndex={isSelected ? 0 : undefined}
                  hidden={!isSelected}
                  className="col-start-1 row-start-1"
                >
                  {/* Inner wrapper holds padding, borders & background per hidden="until-found" spec */}
                  <div className="rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas p-5 sm:p-6">
                    <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-signal-active">
                      {feature.eyebrow}
                    </p>
                    <h3 className="mt-2 font-display text-lg font-medium tracking-[-0.02em] text-ink-primary">
                      {feature.title}
                    </h3>
                    <p className="mt-2.5 text-sm leading-relaxed text-ink-secondary">
                      {feature.summary}
                    </p>

                    <ul className="mt-4 space-y-2.5 border-t border-[var(--border-subtle)] pt-4">
                      {feature.bullets.map((bullet) => (
                        <li
                          key={bullet}
                          className="flex items-start gap-2.5 text-sm text-ink-primary/90"
                        >
                          <span className="mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-[var(--radius-control)] bg-[var(--signal-active-dim)] text-signal-active">
                            <CheckIcon className="size-3" />
                          </span>
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>

                    <dl className="mt-5 grid grid-cols-3 gap-2 border-t border-[var(--border-subtle)] pt-4">
                      {feature.metrics.map((m) => (
                        <div key={m.label}>
                          <dt className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                            {m.label}
                          </dt>
                          <dd className="mt-1 font-mono text-xs font-medium tabular-nums text-ink-primary">
                            {m.value}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right 7 cols: Authentic Calm Obsidian 4-Screen Interactive App Demo */}
        <div className="min-w-0 lg:col-span-7">
          <div className="relative rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-sunken p-2 sm:p-5 lg:p-7">
            <div className="mb-3.5 flex items-center justify-between gap-2 font-mono text-[11px] text-ink-muted">
              <span className="truncate tabular-nums">{copy.windowTag}</span>
              <span className="flex shrink-0 items-center gap-1.5 whitespace-nowrap text-ink-secondary">
                <span
                  className="pulse-dot inline-block size-1.5 rounded-full bg-signal-active"
                  aria-hidden="true"
                />
                {copy.uiThemeTag}
              </span>
            </div>

            <AppWindowMockup
              activeId={activeId}
              onSelectScreen={(id) => selectTab(id)}
              onStepPrev={stepPrev}
              onStepNext={stepNext}
              screens={features.map((f) => ({ id: f.id, label: f.tabLabel }))}
              prevScreenAria={copy.prevScreenAria}
              nextScreenAria={copy.nextScreenAria}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
