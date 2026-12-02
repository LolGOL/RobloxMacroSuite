"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { APP_VERSION, FEATURES, type FeatureId } from "@/data/suite";
import {
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CloseIcon,
  MinusIcon,
  PinIcon,
  PlayIcon,
} from "./Icons";

const MOCKUP_PAGES: readonly { id: FeatureId; shortLabel: string }[] = [
  { id: "anti-afk", shortLabel: "Anti-AFK" },
  { id: "macro-bezier", shortLabel: "Макросы" },
  { id: "autoclicker-watchdog", shortLabel: "Утилиты" },
];

const AFK_MODES = ["Случайный", "Ping-Pong", "Safe Zoom"] as const;

export function FeatureShowcase() {
  const baseId = useId();
  const [activeId, setActiveId] = useState<FeatureId>("anti-afk");

  // Interactive mockup state for realistic dev-utility feel
  const [afkEnabled, setAfkEnabled] = useState(true);
  const [afkModeIdx, setAfkModeIdx] = useState(0);
  const [turboImageMode, setTurboImageMode] = useState(true);
  const [watchdogEnabled, setWatchdogEnabled] = useState(true);
  const [alwaysOnTop, setAlwaysOnTop] = useState(true);

  const tabRefs = useRef<Record<FeatureId, HTMLButtonElement | null>>({
    "anti-afk": null,
    "macro-bezier": null,
    "autoclicker-watchdog": null,
  });
  const panelRefs = useRef<Record<FeatureId, HTMLDivElement | null>>({
    "anti-afk": null,
    "macro-bezier": null,
    "autoclicker-watchdog": null,
  });
  const panelsHostRef = useRef<HTMLDivElement | null>(null);

  // Sync native hidden="until-found" attribute on inactive tab panels
  useEffect(() => {
    for (const feature of FEATURES) {
      const el = panelRefs.current[feature.id];
      if (!el) continue;
      if (feature.id === activeId) {
        el.removeAttribute("hidden");
      } else {
        el.setAttribute("hidden", "until-found");
      }
    }
  }, [activeId]);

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
    const count = FEATURES.length;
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
      selectTab(FEATURES[nextIndex].id, true);
    }
  };

  const activeIndex = FEATURES.findIndex((f) => f.id === activeId);
  const stepPrev = () => {
    const prevIdx = (activeIndex - 1 + FEATURES.length) % FEATURES.length;
    selectTab(FEATURES[prevIdx].id);
  };
  const stepNext = () => {
    const nextIdx = (activeIndex + 1) % FEATURES.length;
    selectTab(FEATURES[nextIdx].id);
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
            01 // МОДУЛИ АВТОМАТИЗАЦИИ
          </p>
          <h2
            id={`${baseId}-heading`}
            className="mt-2 font-display text-2xl font-medium tracking-[-0.025em] text-ink-primary sm:text-3xl"
          >
            Три режима. Одно компактное окно.
          </h2>
        </div>
        <p className="max-w-md text-sm leading-relaxed text-ink-secondary">
          Переключайте вкладки слева или кликайте элементы внутри макета окна
          программы — интерфейс отражает реальную архитектуру утилиты.
        </p>
      </div>

      {/* 5fr / 7fr Asymmetric Grid */}
      <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-12 lg:gap-10">
        {/* Left 5 cols: Accessible Tablist + Active Panel Details */}
        <div className="flex flex-col lg:col-span-5">
          <div
            role="tablist"
            aria-label="Ключевые функции RobloxMacroSuite"
            className="flex flex-col overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas"
          >
            {FEATURES.map((feature, index) => {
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
            {FEATURES.map((feature) => {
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

        {/* Right 7 cols: Stylized Calm Obsidian App Window Mockup */}
        <div className="lg:col-span-7">
          <div className="relative rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-sunken p-4 sm:p-6 lg:p-8">
            {/* Subtle hardware corner coordinates */}
            <div className="mb-4 flex items-center justify-between gap-2 font-mono text-[11px] text-ink-muted">
              <span className="truncate tabular-nums">412×576 FRAMELESS</span>
              <span className="flex shrink-0 items-center gap-1.5 whitespace-nowrap text-ink-secondary">
                <span
                  className="pulse-dot inline-block size-1.5 rounded-full bg-signal-active"
                  aria-hidden="true"
                />
                Calm Obsidian UI
              </span>
            </div>

            {/* Center Window Frame */}
            <div className="mx-auto w-full max-w-[432px] overflow-hidden rounded-[var(--radius-window)] border border-[var(--border-strong)] bg-canvas">
              {/* Custom Frameless Titlebar */}
              <div className="flex h-10 items-center justify-between gap-2 border-b border-[var(--border-subtle)] bg-canvas px-3">
                <div className="flex min-w-0 items-center gap-2">
                  <span
                    className="flex size-4 shrink-0 items-center justify-center rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-elevated font-mono text-[9px] font-semibold text-ink-primary"
                    aria-hidden="true"
                  >
                    R
                  </span>
                  <span className="truncate text-xs font-medium text-ink-primary">
                    RobloxMacroSuite
                  </span>
                  <span className="hidden font-mono text-[10px] tabular-nums text-ink-muted sm:inline">
                    {APP_VERSION}
                  </span>
                  <span className="shrink-0 whitespace-nowrap rounded-[var(--radius-control)] border border-[var(--signal-active-border)] bg-[var(--signal-active-dim)] px-1.5 py-0.5 font-mono text-[9px] font-medium text-signal-active">
                    ROBLOX: ON
                  </span>
                </div>

                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => setAlwaysOnTop((v) => !v)}
                    aria-pressed={alwaysOnTop}
                    aria-label="Поверх всех окон"
                    className={`flex size-6 items-center justify-center rounded-[var(--radius-control)] transition-[background-color,color] duration-[110ms] ease-[var(--ease-snap)] ${
                      alwaysOnTop
                        ? "bg-interactive text-ink-primary"
                        : "text-ink-muted hover:bg-elevated hover:text-ink-secondary"
                    }`}
                  >
                    <PinIcon className="size-3" />
                  </button>
                  <span
                    aria-hidden="true"
                    className="flex size-6 items-center justify-center text-ink-muted"
                  >
                    <MinusIcon className="size-3" />
                  </span>
                  <span
                    aria-hidden="true"
                    className="flex size-6 items-center justify-center text-ink-muted"
                  >
                    <CloseIcon className="size-3" />
                  </span>
                </div>
              </div>

              {/* Screen Viewport Content */}
              <div className="min-h-[344px] bg-canvas p-3.5">
                {activeId === "anti-afk" && (
                  <div className="flex flex-col gap-3">
                    {/* Hero Core Ring */}
                    <div className="flex flex-col items-center justify-center rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-elevated/50 px-4 py-5">
                      <button
                        type="button"
                        onClick={() => setAfkEnabled((v) => !v)}
                        aria-pressed={afkEnabled}
                        className={`group flex size-28 flex-col items-center justify-center rounded-full border-2 transition-[border-color,background-color,transform] duration-[110ms] ease-[var(--ease-snap)] active:scale-[0.98] ${
                          afkEnabled
                            ? "border-signal-active bg-[var(--signal-active-dim)] text-ink-primary"
                            : "border-[var(--border-strong)] bg-elevated text-ink-secondary hover:border-ink-secondary"
                        }`}
                      >
                        <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-secondary">
                          {afkEnabled ? "ACTIVE" : "STANDBY"}
                        </span>
                        <span className="mt-0.5 font-mono text-lg font-semibold tabular-nums text-ink-primary">
                          {afkEnabled ? "02:14" : "00:00"}
                        </span>
                        <span className="mt-0.5 font-mono text-[10px] text-ink-muted">
                          [F10]
                        </span>
                      </button>

                      <p className="mt-3 text-center font-mono text-[11px] tabular-nums text-ink-secondary">
                        {afkEnabled
                          ? "До 20-мин кика: 17:46 • Нажми для паузы"
                          : "Нажмите на ядро или F10 для старта"}
                      </p>
                    </div>

                    {/* Modes + Hotkey Strip */}
                    <div className="rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-elevated p-3">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-muted">
                          РЕЖИМ АКТИВНОСТИ
                        </span>
                        <span className="font-mono text-[10px] tabular-nums text-ink-secondary">
                          60–180 с • Space
                        </span>
                      </div>
                      <div className="mt-2 grid grid-cols-3 gap-1.5">
                        {AFK_MODES.map((mode, idx) => {
                          const active = idx === afkModeIdx;
                          return (
                            <button
                              key={mode}
                              type="button"
                              onClick={() => setAfkModeIdx(idx)}
                              aria-pressed={active}
                              className={`min-h-8 rounded-[var(--radius-control)] border px-2 py-1 text-[11px] font-medium transition-[background-color,border-color,color] duration-[110ms] ease-[var(--ease-snap)] ${
                                active
                                  ? "border-[var(--border-active)] bg-interactive text-ink-primary"
                                  : "border-[var(--border-subtle)] bg-canvas text-ink-secondary hover:text-ink-primary"
                              }`}
                            >
                              {mode}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    {/* Mini-HUD Preview Row */}
                    <div className="flex items-center justify-between rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-sunken px-3 py-2">
                      <span className="text-xs text-ink-secondary">
                        Оверлей Mini-HUD поверх игры
                      </span>
                      <span className="inline-flex items-center gap-1.5 rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-elevated px-2 py-0.5 font-mono text-[10px] tabular-nums text-signal-active">
                        <span className="size-1.5 rounded-full bg-signal-active" />
                        AFK {afkEnabled ? "ON" : "OFF"}
                      </span>
                    </div>
                  </div>
                )}

                {activeId === "macro-bezier" && (
                  <div className="flex flex-col gap-3">
                    {/* Profile + Transport Controls */}
                    <div className="flex items-center justify-between gap-2 rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-elevated p-2.5">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                          Профиль
                        </span>
                        <span className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas px-2 py-1 font-mono text-[11px] text-ink-primary">
                          obby_farm_4k.json
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <span className="inline-flex items-center gap-1 rounded-[var(--radius-control)] border border-[var(--signal-record-border)] bg-[var(--signal-record-dim)] px-2 py-1 font-mono text-[10px] text-[#F5A3A3]">
                          ● REC F6
                        </span>
                        <span className="inline-flex items-center gap-1 rounded-[var(--radius-control)] border border-[var(--signal-active-border)] bg-[var(--signal-active-dim)] px-2 py-1 font-mono text-[10px] text-signal-active">
                          <PlayIcon className="size-2.5" /> F7
                        </span>
                      </div>
                    </div>

                    {/* Step Table */}
                    <div className="overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-elevated">
                      <div className="grid grid-cols-[28px_1fr_92px_58px] border-b border-[var(--border-subtle)] bg-sunken px-2.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                        <span>#</span>
                        <span>Действие</span>
                        <span>Коорд.</span>
                        <span className="text-right">Пауза</span>
                      </div>
                      <div className="divide-y divide-[var(--border-subtle)] font-mono text-[11px] tabular-nums">
                        <div className="grid grid-cols-[28px_1fr_92px_58px] items-center px-2.5 py-2 text-ink-primary">
                          <span className="text-ink-muted">01</span>
                          <span>Bezier Move + LMB</span>
                          <span className="text-ink-secondary">0.482, 0.615</span>
                          <span className="text-right text-ink-secondary">120мс</span>
                        </div>
                        <div className="grid grid-cols-[28px_1fr_92px_58px] items-center bg-interactive/50 px-2.5 py-2 text-ink-primary">
                          <span className="text-signal-active">02</span>
                          <span>click_image [E]</span>
                          <span className="text-signal-active">base64 (94%)</span>
                          <span className="text-right text-ink-secondary">Turbo</span>
                        </div>
                        <div className="grid grid-cols-[28px_1fr_92px_58px] items-center px-2.5 py-2 text-ink-primary">
                          <span className="text-ink-muted">03</span>
                          <span>Key Hold [W]</span>
                          <span className="text-ink-secondary">scan 0x11</span>
                          <span className="text-right text-ink-secondary">850мс</span>
                        </div>
                        <div className="grid grid-cols-[28px_1fr_92px_58px] items-center px-2.5 py-2 text-ink-primary">
                          <span className="text-ink-muted">04</span>
                          <span>Bezier Move + LMB</span>
                          <span className="text-ink-secondary">0.731, 0.240</span>
                          <span className="text-right text-ink-secondary">95мс</span>
                        </div>
                      </div>
                    </div>

                    {/* Interactive Turbo Image Match Toggle */}
                    <div className="flex items-center justify-between rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-elevated px-3 py-2.5">
                      <div>
                        <p className="text-xs font-medium text-ink-primary">
                          Region Snipper + Smooth Bezier
                        </p>
                        <p className="font-mono text-[10px] text-ink-muted">
                          Относительно GetClientRect (1080p–4K)
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setTurboImageMode((v) => !v)}
                        aria-pressed={turboImageMode}
                        className={`rounded-[var(--radius-control)] border px-2.5 py-1 font-mono text-[10px] font-medium transition-[background-color,border-color,color] duration-[110ms] ease-[var(--ease-snap)] ${
                          turboImageMode
                            ? "border-[var(--signal-active-border)] bg-[var(--signal-active-dim)] text-signal-active"
                            : "border-[var(--border-subtle)] bg-canvas text-ink-secondary"
                        }`}
                      >
                        {turboImageMode ? "TURBO: ON" : "BEZIER: ON"}
                      </button>
                    </div>
                  </div>
                )}

                {activeId === "autoclicker-watchdog" && (
                  <div className="flex flex-col gap-3">
                    {/* AutoClicker Card */}
                    <div className="rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-elevated p-3">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-medium text-ink-primary">
                          Автокликер / Удержание
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas px-1.5 py-0.5 font-mono text-[10px] text-ink-secondary">
                            F9
                          </span>
                          <span className="rounded-[var(--radius-control)] border border-[var(--signal-active-border)] bg-[var(--signal-active-dim)] px-1.5 py-0.5 font-mono text-[10px] text-signal-active">
                            SPAM
                          </span>
                        </div>
                      </div>
                      <div className="mt-2.5 grid grid-cols-3 gap-2 font-mono text-[11px] tabular-nums">
                        <div className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas px-2 py-1.5">
                          <span className="block text-[9px] text-ink-muted">КНОПКА</span>
                          <span className="text-ink-primary">ЛКМ</span>
                        </div>
                        <div className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas px-2 py-1.5">
                          <span className="block text-[9px] text-ink-muted">МИН / МАКС</span>
                          <span className="text-ink-primary">45–85 мс</span>
                        </div>
                        <div className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas px-2 py-1.5">
                          <span className="block text-[9px] text-ink-muted">ФИЛЬТР</span>
                          <span className="text-ink-primary">Only Roblox</span>
                        </div>
                      </div>
                    </div>

                    {/* VIP-Watchdog Card */}
                    <div className="rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-elevated p-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-xs font-medium text-ink-primary">
                            VIP-Watchdog и авто-перезапуск
                          </p>
                          <p className="font-mono text-[10px] text-ink-muted">
                            Коды: 267 / 277 / 278 / 279 / 529
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => setWatchdogEnabled((v) => !v)}
                          aria-pressed={watchdogEnabled}
                          className={`rounded-[var(--radius-control)] border px-2.5 py-1 font-mono text-[10px] font-medium transition-[background-color,border-color,color] duration-[110ms] ease-[var(--ease-snap)] ${
                            watchdogEnabled
                              ? "border-[var(--signal-active-border)] bg-[var(--signal-active-dim)] text-signal-active"
                              : "border-[var(--border-subtle)] bg-canvas text-ink-secondary"
                          }`}
                        >
                          {watchdogEnabled ? "WATCHING" : "PAUSED"}
                        </button>
                      </div>

                      <div className="mt-2.5 rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-sunken px-2.5 py-2 font-mono text-[10px] text-ink-secondary">
                        roblox://placeId=1537690962&amp;linkCode=••••
                      </div>

                      <div className="mt-2 flex items-center justify-between font-mono text-[10px] tabular-nums text-ink-muted">
                        <span>Прогрузка карты: 15.0 с</span>
                        <span className="text-ink-secondary">
                          Авто-старт: AFK + Макрос
                        </span>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Bottom PageIndicatorBar (mirrors real PySide6 footer nav) */}
              <div className="flex h-11 items-center justify-between border-t border-[var(--border-subtle)] bg-sunken px-3">
                <button
                  type="button"
                  onClick={stepPrev}
                  aria-label="Предыдущий экран окна"
                  className="flex size-7 items-center justify-center rounded-[var(--radius-control)] text-ink-secondary transition-[background-color,color] duration-[110ms] ease-[var(--ease-snap)] hover:bg-elevated hover:text-ink-primary"
                >
                  <ChevronLeftIcon className="size-3.5" />
                </button>

                <div className="flex items-center gap-1.5">
                  {MOCKUP_PAGES.map((page) => {
                    const current = page.id === activeId;
                    return (
                      <button
                        key={page.id}
                        type="button"
                        onClick={() => selectTab(page.id)}
                        aria-current={current ? "true" : undefined}
                        className={`rounded-[var(--radius-control)] px-2.5 py-1 font-mono text-[11px] transition-[background-color,color] duration-[110ms] ease-[var(--ease-snap)] ${
                          current
                            ? "bg-interactive text-ink-primary"
                            : "text-ink-muted hover:text-ink-secondary"
                        }`}
                      >
                        {page.shortLabel}
                      </button>
                    );
                  })}
                </div>

                <button
                  type="button"
                  onClick={stepNext}
                  aria-label="Следующий экран окна"
                  className="flex size-7 items-center justify-center rounded-[var(--radius-control)] text-ink-secondary transition-[background-color,color] duration-[110ms] ease-[var(--ease-snap)] hover:bg-elevated hover:text-ink-primary"
                >
                  <ChevronRightIcon className="size-3.5" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
