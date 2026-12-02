"use client";

import { useEffect, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { APP_VERSION, type FeatureId, type Locale } from "@/data/suite";
import { useLocale } from "@/context/LocaleContext";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CloseIcon,
  DownloadIcon,
  MinusIcon,
  PinIcon,
  PlusIcon,
  PowerIcon,
  SaveIcon,
  TrashIcon,
  UploadIcon,
  WrenchIcon,
} from "./Icons";

interface AppWindowMockupProps {
  activeId: FeatureId;
  onSelectScreen: (id: FeatureId) => void;
  onStepPrev: () => void;
  onStepNext: () => void;
  screens: readonly { id: FeatureId; label: string }[];
  prevScreenAria: string;
  nextScreenAria: string;
}

interface MacroStep {
  id: number;
  action: string;
  params: string;
  delay: string;
}

const INITIAL_STEPS: readonly MacroStep[] = [
  { id: 1, action: "Move+Click", params: "0.482, 0.615 (LMB)", delay: "0.120" },
  { id: 2, action: "Find Image", params: "btn_collect.png (94%)", delay: "0.050" },
  { id: 3, action: "Key Hold", params: "W (scan 0x11)", delay: "0.850" },
  { id: 4, action: "Move+Click", params: "0.731, 0.240 (LMB)", delay: "0.095" },
];

const AFK_KEYS = ["W", "A", "S", "D", "SPACE"] as const;
type AfkKey = (typeof AFK_KEYS)[number];
type AfkModeKey = "random" | "ping-pong" | "zoom";

function formatClock(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

interface MockupText {
  robloxStatus: string;
  statusIdle: string;
  statusActive: string;
  statusRec: string;
  pinAria: string;
  minAria: string;
  closeAria: string;
  trayBanner: string;
  trayRestore: string;
  afkStart: string;
  afkStop: string;
  afkStopped: string;
  afkRunning: string;
  modePrefix: string;
  readyToStart: string;
  activeTick: string;
  modes: Record<AfkModeKey, string>;
  presets: readonly { id: string; label: string; min: number; max: number; mode: AfkModeKey; keys: AfkKey[] }[];
  intervalLabel: string;
  secUnit: string;
  autoFocus: string;
  keysLabel: string;
  logDefault: string;
  profileLabel: string;
  noProfiles: string;
  loopsLabel: string;
  speedLabel: string;
  colAction: string;
  colParams: string;
  colDelay: string;
  delLabel: string;
  applyBtn: string;
  addStepBtn: string;
  addImgBtn: string;
  stpUnit: string;
  scaleDelaysBtn: string;
  pruneBtn: string;
  deleteBtn: string;
  clearBtn: string;
  emptyTableHint: string;
  autoclickerTitle: string;
  buttonLabel: string;
  spam: string;
  hold: string;
  toggleMode: string;
  holdMode: string;
  robloxOnly: string;
  watchdogTitle: string;
  relaunchLabel: string;
  loadDelayLabel: string;
  softClickLabel: string;
  autoStartAfk: string;
  autoStartMacro: string;
  currentOption: string;
  watchdogDisabled: string;
  watchdogActive: string;
  globalHotkeysTitle: string;
  resetBtn: string;
  hotkeyLabels: {
    rec: string;
    play: string;
    stop: string;
    afk: string;
  };
  hotkeyHint: string;
  hotkeyListening: string;
  windowTrayTitle: string;
  alwaysOnTop: string;
  minimizeOnClose: string;
  startMinimized: string;
  miniHud: string;
  systemBehaviorTitle: string;
  onlyWhenActive: string;
  startWithWindows: string;
  interfaceLang: string;
  aboutTitle: string;
  updatesNotChecked: string;
  updatesChecking: string;
  updatesUpToDate: string;
  checkUpdatesBtn: string;
}

const MOCKUP_TEXT: Record<Locale, MockupText> = {
  en: {
    robloxStatus: "ROBLOX: BACKGROUND",
    statusIdle: "IDLE",
    statusActive: "ACTIVE",
    statusRec: "REC",
    pinAria: "Always on Top",
    minAria: "Minimize to tray",
    closeAria: "Close window",
    trayBanner: "Minimized to system tray",
    trayRestore: "Restore window",
    afkStart: "START",
    afkStop: "STOP",
    afkStopped: "ANTI-AFK STOPPED",
    afkRunning: "ANTI-AFK RUNNING",
    modePrefix: "Mode",
    readyToStart: "ready to start",
    activeTick: "monitoring idle timer",
    modes: {
      random: "Random",
      "ping-pong": "Ping-Pong",
      zoom: "Zoom",
    },
    presets: [
      { id: "jump", label: "Jump 15-55s", min: 15, max: 55, mode: "random", keys: ["SPACE"] },
      { id: "farm", label: "Farm 60-180s", min: 60, max: 180, mode: "ping-pong", keys: ["W", "A", "S", "D"] },
      { id: "ping", label: "Ping 5-10m", min: 300, max: 600, mode: "zoom", keys: ["SPACE"] },
    ],
    intervalLabel: "Interval:",
    secUnit: "s",
    autoFocus: "Auto-focus",
    keysLabel: "Keys:",
    logDefault: "Waiting for Anti-AFK events...",
    profileLabel: "PROFILE",
    noProfiles: "(no profiles)",
    loopsLabel: "Loops",
    speedLabel: "Speed",
    colAction: "ACTION",
    colParams: "PARAMS",
    colDelay: "DEL. (S)",
    delLabel: "Del.:",
    applyBtn: "Apply",
    addStepBtn: "+ Step",
    addImgBtn: "+ Img",
    stpUnit: "STP",
    scaleDelaysBtn: "×t Delays",
    pruneBtn: "Prune",
    deleteBtn: "Delete",
    clearBtn: "Clear",
    emptyTableHint: "No steps — click + Step or + Img to add",
    autoclickerTitle: "AUTOCLICKER / HOLD ENGINE",
    buttonLabel: "Button:",
    spam: "Spam",
    hold: "Hold",
    toggleMode: "Toggle",
    holdMode: "Hold-to-run",
    robloxOnly: "Roblox Only",
    watchdogTitle: "AUTO-RECONNECT (WATCHDOG)",
    relaunchLabel: "Auto-relaunch on crash / VIP reconnect",
    loadDelayLabel: "Load delay:",
    softClickLabel: "Soft-click «Reconnect»",
    autoStartAfk: "Auto-start Anti-AFK",
    autoStartMacro: "Auto-start macro:",
    currentOption: "(current)",
    watchdogDisabled: "Status: Disabled",
    watchdogActive: "Status: Watching RobloxPlayerBeta.exe (267/277/279/529)",
    globalHotkeysTitle: "GLOBAL HOTKEYS",
    resetBtn: "Reset",
    hotkeyLabels: {
      rec: "Record / Stop Rec",
      play: "Play Macro",
      stop: "Stop All",
      afk: "Anti-AFK (Start / Stop)",
    },
    hotkeyHint: "Click a keycap and press a key (Esc to cancel)",
    hotkeyListening: "Press key...",
    windowTrayTitle: "WINDOW & SYSTEM TRAY",
    alwaysOnTop: "Always on Top",
    minimizeOnClose: "Minimize to tray on close",
    startMinimized: "Start minimized to tray",
    miniHud: "In-game mini-widget (HUD)",
    systemBehaviorTitle: "SYSTEM & BEHAVIOR",
    onlyWhenActive: "Only when RobloxPlayerBeta.exe is active",
    startWithWindows: "Start with Windows (HKCU)",
    interfaceLang: "Interface language",
    aboutTitle: "ABOUT & UPDATES",
    updatesNotChecked: "Updates not checked yet",
    updatesChecking: "Checking GitHub Releases...",
    updatesUpToDate: `Up to date (${APP_VERSION})`,
    checkUpdatesBtn: "Check for updates",
  },
  ru: {
    robloxStatus: "ROBLOX: В ФОНЕ",
    statusIdle: "IDLE",
    statusActive: "ACTIVE",
    statusRec: "REC",
    pinAria: "Поверх всех окон",
    minAria: "Свернуть в трей",
    closeAria: "Закрыть окно",
    trayBanner: "Свёрнуто в системный трей",
    trayRestore: "Развернуть окно",
    afkStart: "ЗАПУСК",
    afkStop: "СТОП",
    afkStopped: "ANTI-AFK ОСТАНОВЛЕН",
    afkRunning: "ANTI-AFK АКТИВЕН",
    modePrefix: "Режим",
    readyToStart: "готов к запуску",
    activeTick: "отслеживание таймера AFK",
    modes: {
      random: "Случайная",
      "ping-pong": "Ping-Pong",
      zoom: "Зум",
    },
    presets: [
      { id: "jump", label: "Прыжок 15-55с", min: 15, max: 55, mode: "random", keys: ["SPACE"] },
      { id: "farm", label: "Фарм 60-180с", min: 60, max: 180, mode: "ping-pong", keys: ["W", "A", "S", "D"] },
      { id: "ping", label: "Пинг 5-10м", min: 300, max: 600, mode: "zoom", keys: ["SPACE"] },
    ],
    intervalLabel: "Интервал:",
    secUnit: "с",
    autoFocus: "Авто-фокус",
    keysLabel: "Клавиши:",
    logDefault: "Ожидание событий Anti-AFK...",
    profileLabel: "PROFILE",
    noProfiles: "(нет профилей)",
    loopsLabel: "Loops",
    speedLabel: "Speed",
    colAction: "ACTION",
    colParams: "PARAMS",
    colDelay: "DEL. (S)",
    delLabel: "Del.:",
    applyBtn: "Apply",
    addStepBtn: "+ Step",
    addImgBtn: "+ Img",
    stpUnit: "STP",
    scaleDelaysBtn: "×t Delays",
    pruneBtn: "Prune",
    deleteBtn: "Delete",
    clearBtn: "Clear",
    emptyTableHint: "Нет шагов — нажмите + Step или + Img",
    autoclickerTitle: "AUTOCLICKER / HOLD ENGINE",
    buttonLabel: "Кнопка:",
    spam: "Spam",
    hold: "Hold",
    toggleMode: "Toggle",
    holdMode: "Hold-to-run",
    robloxOnly: "Только Roblox",
    watchdogTitle: "AUTO-RECONNECT (WATCHDOG)",
    relaunchLabel: "Авто-перезапуск при краше / VIP реконнект",
    loadDelayLabel: "Задержка:",
    softClickLabel: "Soft-click «Reconnect»",
    autoStartAfk: "Авто-старт Anti-AFK",
    autoStartMacro: "Авто-старт макроса:",
    currentOption: "(текущий)",
    watchdogDisabled: "Статус: Отключен",
    watchdogActive: "Статус: Мониторинг RobloxPlayerBeta.exe (267/277/279/529)",
    globalHotkeysTitle: "GLOBAL HOTKEYS",
    resetBtn: "Reset",
    hotkeyLabels: {
      rec: "Запись / Стоп записи",
      play: "Запуск макроса",
      stop: "Остановить всё",
      afk: "Anti-AFK (Старт / Стоп)",
    },
    hotkeyHint: "Нажмите на кнопку и клавишу (Esc — отмена)",
    hotkeyListening: "Нажмите...",
    windowTrayTitle: "WINDOW & SYSTEM TRAY",
    alwaysOnTop: "Поверх всех окон",
    minimizeOnClose: "Сворачивать в трей при закрытии",
    startMinimized: "Запуск свёрнутым в трей",
    miniHud: "Мини-виджет в игре (HUD)",
    systemBehaviorTitle: "SYSTEM & BEHAVIOR",
    onlyWhenActive: "Только когда активен RobloxPlayerBeta.exe",
    startWithWindows: "Запуск с Windows (HKCU)",
    interfaceLang: "Язык интерфейса",
    aboutTitle: "ABOUT & UPDATES",
    updatesNotChecked: "Обновления не проверялись",
    updatesChecking: "Проверка GitHub Releases...",
    updatesUpToDate: `Актуальная версия (${APP_VERSION})`,
    checkUpdatesBtn: "Проверить обновления",
  },
};

function MiniSwitch({
  checked,
  onToggle,
  label,
}: {
  checked: boolean;
  onToggle: () => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={onToggle}
      className={`relative inline-flex h-[18px] w-[32px] shrink-0 items-center rounded-full border transition-colors duration-[110ms] ease-[var(--ease-snap)] ${
        checked
          ? "border-[var(--border-active)] bg-[#eceef2]"
          : "border-[var(--border-strong)] bg-[#22252c]"
      }`}
    >
      <span
        className={`inline-block size-3 rounded-full transition-transform duration-[110ms] ease-[var(--ease-snap)] ${
          checked ? "translate-x-[15px] bg-[#111215]" : "translate-x-[2px] bg-[#eceef2]"
        }`}
      />
    </button>
  );
}

export function AppWindowMockup({
  activeId,
  onSelectScreen,
  onStepPrev,
  onStepNext,
  screens,
  prevScreenAria,
  nextScreenAria,
}: AppWindowMockupProps) {
  const { locale, setLocale } = useLocale();
  const t = MOCKUP_TEXT[locale];

  // Window Chrome State
  const [alwaysOnTop, setAlwaysOnTop] = useState(true);
  const [trayMinimized, setTrayMinimized] = useState(false);

  // Screen 1: Anti-AFK State
  const [afkRunning, setAfkRunning] = useState(false);
  const [afkSeconds, setAfkSeconds] = useState(18);
  const [afkMode, setAfkMode] = useState<AfkModeKey>("random");
  const [intervalMin, setIntervalMin] = useState("15");
  const [intervalMax, setIntervalMax] = useState("55");
  const [autoFocus, setAutoFocus] = useState(true);
  const [selectedKeys, setSelectedKeys] = useState<AfkKey[]>(["SPACE"]);
  const [afkLog, setAfkLog] = useState<string | null>(null);

  // Screen 2: Macros State
  const [profileName, setProfileName] = useState("obby_farm_4k.json");
  const [macroState, setMacroState] = useState<"idle" | "rec" | "play">("idle");
  const [playStepIdx, setPlayStepIdx] = useState(0);
  const [loops, setLoops] = useState("1");
  const [infiniteLoops, setInfiniteLoops] = useState(false);
  const [speed, setSpeed] = useState("1,00");
  const [jitterEnabled, setJitterEnabled] = useState(true);
  const [mouseEnabled, setMouseEnabled] = useState(true);
  const [relCoords, setRelCoords] = useState(true);
  const [smoothBezier, setSmoothBezier] = useState(true);
  const [steps, setSteps] = useState<MacroStep[]>([...INITIAL_STEPS]);
  const [selectedStepId, setSelectedStepId] = useState<number>(1);
  const [delayInput, setDelayInput] = useState("0,0500");
  const [macroToast, setMacroToast] = useState<string | null>(null);

  // Screen 3: Utilities State
  const [clickerEnabled, setClickerEnabled] = useState(false);
  const [clickButton, setClickButton] = useState("LMB (Left)");
  const [clickEngineMode, setClickEngineMode] = useState<"spam" | "hold">("spam");
  const [clickMinMs, setClickMinMs] = useState("45");
  const [clickMaxMs, setClickMaxMs] = useState("85");
  const [clickTriggerMode, setClickTriggerMode] = useState<"toggle" | "hold">("toggle");
  const [robloxOnly, setRobloxOnly] = useState(true);

  const [watchdogEnabled, setWatchdogEnabled] = useState(false);
  const [autoRelaunch, setAutoRelaunch] = useState(true);
  const [vipUrl, setVipUrl] = useState("");
  const [loadDelay, setLoadDelay] = useState("20");
  const [softClickReconnect, setSoftClickReconnect] = useState(true);
  const [autoStartAfk, setAutoStartAfk] = useState(true);
  const [autoStartMacro, setAutoStartMacro] = useState(true);
  const [autoStartMacroProfile, setAutoStartMacroProfile] = useState("(current)");

  // Screen 4: Settings State
  const [hotkeys, setHotkeys] = useState({
    rec: "F6",
    play: "F7",
    stop: "F8",
    afk: "F10",
  });
  const [rebindingKey, setRebindingKey] = useState<keyof typeof hotkeys | null>(null);
  const [minimizeOnClose, setMinimizeOnClose] = useState(true);
  const [startMinimized, setStartMinimized] = useState(false);
  const [miniHud, setMiniHud] = useState(false);
  const [onlyWhenActive, setOnlyWhenActive] = useState(true);
  const [startWithWindows, setStartWithWindows] = useState(false);
  const [updateStatus, setUpdateStatus] = useState<"idle" | "checking" | "latest">("idle");

  // Live Anti-AFK timer + simulated event log
  useEffect(() => {
    if (!afkRunning) return;
    const timer = window.setInterval(() => {
      setAfkSeconds((prev) => {
        const next = prev >= 1200 ? 0 : prev + 1;
        if (next % 7 === 0) {
          const activeKey = selectedKeys[0] ?? "SPACE";
          setAfkLog(
            locale === "ru"
              ? `[${formatClock(next)}] Отправлено нажатие [${activeKey}] (${t.modes[afkMode]})`
              : `[${formatClock(next)}] Dispatched scan code [${activeKey}] (${t.modes[afkMode]})`
          );
        }
        return next;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [afkRunning, afkMode, selectedKeys, locale, t.modes]);

  // Simulated macro step playback ticker
  useEffect(() => {
    if (macroState !== "play" || steps.length === 0) return;
    const ticker = window.setInterval(() => {
      setPlayStepIdx((prev) => (prev + 1) % steps.length);
    }, 900);
    return () => window.clearInterval(ticker);
  }, [macroState, steps.length]);

  const toggleAfk = () => {
    setAfkRunning((prev) => {
      const next = !prev;
      setAfkLog(
        next
          ? locale === "ru"
            ? `Anti-AFK запущен • интервал ${intervalMin}–${intervalMax}с`
            : `Anti-AFK started • interval ${intervalMin}–${intervalMax}s`
          : locale === "ru"
            ? `Anti-AFK остановлен на ${formatClock(afkSeconds)}`
            : `Anti-AFK stopped at ${formatClock(afkSeconds)}`
      );
      return next;
    });
  };

  const applyPreset = (preset: MockupText["presets"][number]) => {
    setIntervalMin(String(preset.min));
    setIntervalMax(String(preset.max));
    setAfkMode(preset.mode);
    setSelectedKeys(preset.keys);
    setAfkLog(
      locale === "ru"
        ? `Пресет: ${preset.label} • ${t.modes[preset.mode]}`
        : `Preset applied: ${preset.label} • ${t.modes[preset.mode]}`
    );
  };

  const toggleAfkKey = (key: AfkKey) => {
    setSelectedKeys((prev) => {
      const exists = prev.includes(key);
      if (exists && prev.length === 1) return prev;
      const next = exists ? prev.filter((k) => k !== key) : [...prev, key];
      setAfkLog(
        locale === "ru"
          ? `Активные клавиши: ${next.join(", ")}`
          : `Active keys: ${next.join(", ")}`
      );
      return next;
    });
  };

  const handleHotkeyCapture = (
    e: ReactKeyboardEvent<HTMLButtonElement>,
    slot: keyof typeof hotkeys
  ) => {
    if (rebindingKey !== slot) return;
    e.preventDefault();
    e.stopPropagation();
    if (e.key === "Escape") {
      setRebindingKey(null);
      return;
    }
    const normalized =
      e.key === " " ? "SPACE" : e.key.toUpperCase();
    setHotkeys((prev) => ({ ...prev, [slot]: normalized.slice(0, 6) }));
    setRebindingKey(null);
  };

  const handleCheckUpdates = () => {
    setUpdateStatus("checking");
    window.setTimeout(() => {
      setUpdateStatus("latest");
    }, 650);
  };

  const isAnyActive = afkRunning || macroState === "play" || clickerEnabled || watchdogEnabled;
  const statusPillLabel =
    macroState === "rec"
      ? t.statusRec
      : isAnyActive
        ? t.statusActive
        : t.statusIdle;

  const currentLogText = afkLog ?? t.logDefault;

  return (
    <div className="mx-auto w-full max-w-[412px] min-w-0 overflow-hidden rounded-[8px] border border-[var(--border-strong)] bg-[#111215] shadow-[0_24px_60px_rgba(0,0,0,0.65)]">
      {/* Real Calm Obsidian Titlebar */}
      <div className="flex h-10 items-center justify-between gap-2 border-b border-[var(--border-subtle)] bg-[#141519] px-3">
        <div className="flex min-w-0 items-center gap-2">
          <span
            className="size-3.5 shrink-0 rounded-[3px] border border-white/15 bg-[#3f4451]"
            aria-hidden="true"
          />
          <span className="shrink-0 font-sans text-[11px] font-bold tracking-[0.02em] text-[#eceef2]">
            ROBLOX MACRO
          </span>
          <span className="truncate font-mono text-[10px] tracking-[0.02em] text-[#8a91a0]">
            {t.robloxStatus}
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-1">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 font-mono text-[10px] font-medium ${
              macroState === "rec"
                ? "border-[var(--signal-record-border)] bg-[var(--signal-record-dim)] text-[#fca5a5]"
                : isAnyActive
                  ? "border-[var(--signal-active-border)] bg-[var(--signal-active-dim)] text-signal-active"
                  : "border-[var(--border-subtle)] bg-[#1b1d22] text-[#8a91a0]"
            }`}
          >
            <span
              className={`size-1.5 rounded-full ${
                macroState === "rec"
                  ? "bg-signal-record"
                  : isAnyActive
                    ? "pulse-dot bg-signal-active"
                    : "bg-[#585e6b]"
              }`}
              aria-hidden="true"
            />
            {statusPillLabel}
          </span>

          <button
            type="button"
            onClick={() => setAlwaysOnTop((v) => !v)}
            aria-pressed={alwaysOnTop}
            aria-label={t.pinAria}
            title={t.pinAria}
            className={`flex size-6 items-center justify-center rounded-[4px] border transition-colors duration-[110ms] ${
              alwaysOnTop
                ? "border-white/15 bg-[#262a33] text-[#eceef2]"
                : "border-transparent text-[#8a91a0] hover:bg-[#1e2128] hover:text-[#eceef2]"
            }`}
          >
            <PinIcon className="size-3" />
          </button>

          <button
            type="button"
            onClick={() => setTrayMinimized((v) => !v)}
            aria-label={t.minAria}
            title={t.minAria}
            className="flex size-6 items-center justify-center rounded-[4px] text-[#8a91a0] transition-colors duration-[110ms] hover:bg-[#1e2128] hover:text-[#eceef2]"
          >
            <MinusIcon className="size-3" />
          </button>

          <button
            type="button"
            onClick={() => {
              if (minimizeOnClose) {
                setTrayMinimized(true);
              } else {
                setAfkRunning(false);
                setMacroState("idle");
                setClickerEnabled(false);
                setWatchdogEnabled(false);
              }
            }}
            aria-label={t.closeAria}
            title={t.closeAria}
            className="flex size-6 items-center justify-center rounded-[4px] text-[#8a91a0] transition-colors duration-[110ms] hover:bg-[#2b1d20] hover:text-[#fca5a5]"
          >
            <CloseIcon className="size-3" />
          </button>
        </div>
      </div>

      {/* Main Window Body */}
      {trayMinimized ? (
        <div className="flex min-h-[468px] flex-col items-center justify-center gap-3 bg-[#111215] p-6 text-center">
          <div className="flex size-11 items-center justify-center rounded-full border border-[var(--border-strong)] bg-[#181a1f] text-signal-active">
            <PowerIcon className="size-5" />
          </div>
          <p className="font-mono text-xs text-ink-secondary">{t.trayBanner}</p>
          <button
            type="button"
            onClick={() => setTrayMinimized(false)}
            className="rounded-[5px] border border-[var(--border-strong)] bg-[#22252c] px-3.5 py-1.5 font-mono text-xs font-medium text-[#eceef2] transition-colors hover:bg-[#2a2e37]"
          >
            {t.trayRestore}
          </button>
        </div>
      ) : (
        <div className="flex min-h-[468px] flex-col justify-between bg-[#111215] p-3">
          {/* Screen 1: Anti-AFK */}
          {activeId === "anti-afk" && (
            <div className="flex flex-1 flex-col justify-between gap-2.5">
              {/* Center Power Button + Timer */}
              <div className="flex flex-col items-center justify-center pt-2">
                <button
                  type="button"
                  onClick={toggleAfk}
                  aria-pressed={afkRunning}
                  className={`group relative flex size-[144px] items-center justify-center rounded-full border transition-all duration-150 active:scale-[0.98] ${
                    afkRunning
                      ? "border-signal-active/45 bg-[#121e1a] shadow-[0_0_28px_rgba(16,185,129,0.16)]"
                      : "border-white/[0.06] bg-[#16181d] hover:border-white/15"
                  }`}
                >
                  <span
                    className={`flex size-[112px] flex-col items-center justify-center rounded-full border transition-colors duration-150 ${
                      afkRunning
                        ? "border-signal-active/55 bg-[#172822]"
                        : "border-white/10 bg-[#1c1e24] group-hover:bg-[#21242b]"
                    }`}
                  >
                    <PowerIcon
                      className={`size-5 ${
                        afkRunning ? "text-signal-active" : "text-[#8a91a0]"
                      }`}
                    />
                    <span className="mt-1.5 font-sans text-sm font-bold tracking-[0.04em] text-[#eceef2]">
                      {afkRunning ? t.afkStop : t.afkStart}
                    </span>
                    <span className="mt-0.5 font-mono text-[10px] tracking-[0.04em] text-[#8a91a0]">
                      ANTI-AFK
                    </span>
                  </span>
                </button>

                <div className="mt-3.5 text-center">
                  <p className="font-mono text-xs font-semibold tabular-nums tracking-[0.02em] text-[#eceef2]">
                    <span className={afkRunning ? "text-signal-active" : "text-[#eceef2]"}>
                      {afkRunning ? t.afkRunning : t.afkStopped}
                    </span>
                    <span className="mx-2 text-[#585e6b]">•</span>
                    <span>{formatClock(afkSeconds)} / 20:00</span>
                  </p>
                  <p className="mt-1 font-sans text-[11px] text-[#8a91a0]">
                    {t.modePrefix}: {t.modes[afkMode]} •{" "}
                    {afkRunning ? t.activeTick : t.readyToStart}
                  </p>
                </div>

                {/* Live LOG Bar */}
                <div className="mt-3 flex w-full items-center gap-2 rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] px-3 py-2 font-mono text-[11px]">
                  <span className="shrink-0 font-semibold text-[#585e6b]">LOG</span>
                  <span className="truncate text-[#8a91a0]">{currentLogText}</span>
                </div>
              </div>

              {/* Bottom Controls Panel */}
              <div className="rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2.5">
                {/* Presets */}
                <div className="grid grid-cols-3 gap-1.5">
                  {t.presets.map((preset) => (
                    <button
                      key={preset.id}
                      type="button"
                      onClick={() => applyPreset(preset)}
                      className="rounded-[4px] border border-[var(--border-subtle)] bg-[#1e2027] px-2 py-1.5 font-sans text-[10px] font-medium text-[#cbd0da] transition-colors hover:border-[var(--border-strong)] hover:bg-[#262932] hover:text-[#eceef2]"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>

                {/* Mode Tabs */}
                <div className="mt-2 grid grid-cols-3 rounded-[5px] border border-[var(--border-subtle)] bg-[#111215] p-0.5">
                  {(["random", "ping-pong", "zoom"] as const).map((modeKey) => {
                    const active = afkMode === modeKey;
                    return (
                      <button
                        key={modeKey}
                        type="button"
                        onClick={() => {
                          setAfkMode(modeKey);
                          setAfkLog(
                            locale === "ru"
                              ? `Выбран режим: ${t.modes[modeKey]}`
                              : `Mode switched to ${t.modes[modeKey]}`
                          );
                        }}
                        aria-pressed={active}
                        className={`rounded-[4px] py-1 font-sans text-[11px] font-medium transition-colors ${
                          active
                            ? "bg-[#252830] text-[#eceef2]"
                            : "text-[#8a91a0] hover:text-[#eceef2]"
                        }`}
                      >
                        {t.modes[modeKey]}
                      </button>
                    );
                  })}
                </div>

                {/* Interval & Auto-focus */}
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <div className="flex items-center gap-1.5">
                    <span className="text-[#8a91a0]">{t.intervalLabel}</span>
                    <input
                      type="text"
                      inputMode="numeric"
                      aria-label="Interval min"
                      value={intervalMin}
                      onChange={(e) => setIntervalMin(e.target.value)}
                      className="w-10 sm:w-11 rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-1.5 py-1 text-center font-mono text-[11px] tabular-nums text-[#eceef2] focus:border-[var(--border-active)] focus:outline-none"
                    />
                    <span className="text-[#585e6b]">—</span>
                    <div className="flex items-center rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-1.5 py-1">
                      <input
                        type="text"
                        inputMode="numeric"
                        aria-label="Interval max"
                        value={intervalMax}
                        onChange={(e) => setIntervalMax(e.target.value)}
                        className="w-7 bg-transparent text-center font-mono text-[11px] tabular-nums text-[#eceef2] focus:outline-none"
                      />
                      <span className="font-mono text-[10px] text-[#8a91a0]">
                        {t.secUnit}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <MiniSwitch
                      checked={autoFocus}
                      onToggle={() => {
                        setAutoFocus((v) => {
                          const next = !v;
                          setAfkLog(
                            locale === "ru"
                              ? `Авто-фокус: ${next ? "вкл" : "выкл"}`
                              : `Auto-focus: ${next ? "enabled" : "disabled"}`
                          );
                          return next;
                        });
                      }}
                      label={t.autoFocus}
                    />
                    <span className="text-[11px] text-[#cbd0da]">{t.autoFocus}</span>
                  </div>
                </div>

                {/* Keys Row */}
                <div className="mt-2.5 flex items-center gap-1.5 text-[11px]">
                  <span className="shrink-0 text-[#8a91a0]">{t.keysLabel}</span>
                  <div className="flex min-w-0 flex-1 items-center gap-1">
                    {AFK_KEYS.map((key) => {
                      const active = selectedKeys.includes(key);
                      return (
                        <button
                          key={key}
                          type="button"
                          onClick={() => toggleAfkKey(key)}
                          aria-pressed={active}
                          className={`h-7 rounded-[4px] border font-mono text-[10px] font-semibold transition-colors ${
                            key === "SPACE" ? "min-w-0 flex-1 px-1.5 sm:px-2" : "w-6 shrink-0 sm:w-7"
                          } ${
                            active
                              ? "border-[var(--border-active)] bg-[#282c36] text-[#eceef2]"
                              : "border-[var(--border-subtle)] bg-[#1c1e24] text-[#8a91a0] hover:text-[#eceef2]"
                          }`}
                        >
                          {key}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Screen 2: Macros */}
          {activeId === "macro-bezier" && (
            <div className="flex flex-1 flex-col gap-2">
              {/* Profile Bar */}
              <div className="flex flex-wrap items-center gap-1.5 rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2">
                <span className="shrink-0 font-mono text-[10px] font-semibold uppercase tracking-[0.04em] text-[#8a91a0]">
                  {t.profileLabel}
                </span>
                <select
                  aria-label={t.profileLabel}
                  value={profileName}
                  onChange={(e) => {
                    setProfileName(e.target.value);
                    setMacroToast(e.target.value);
                  }}
                  className="min-w-[110px] flex-1 rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-2 py-1 font-sans text-[11px] text-[#eceef2] focus:border-[var(--border-active)] focus:outline-none"
                >
                  <option value="obby_farm_4k.json">obby_farm_4k.json</option>
                  <option value="bee_swarm_loop.json">bee_swarm_loop.json</option>
                  <option value={t.noProfiles}>{t.noProfiles}</option>
                </select>
                <div className="flex shrink-0 items-center gap-1">
                  {[
                    { icon: PlusIcon, label: "New profile", action: () => setSteps([...INITIAL_STEPS]) },
                    { icon: SaveIcon, label: "Save profile", action: () => setMacroToast("Saved") },
                    { icon: WrenchIcon, label: "Edit profile", action: () => setMacroToast("Edit") },
                    { icon: DownloadIcon, label: "Import profile", action: () => setMacroToast("Import") },
                    { icon: UploadIcon, label: "Export profile", action: () => setMacroToast("Export") },
                  ].map(({ icon: Icon, label, action }) => (
                    <button
                      key={label}
                      type="button"
                      onClick={action}
                      aria-label={label}
                      title={label}
                      className="flex size-6 items-center justify-center rounded-[4px] border border-[var(--border-subtle)] bg-[#1e2027] text-[#8a91a0] transition-colors hover:border-[var(--border-strong)] hover:text-[#eceef2]"
                    >
                      <Icon className="size-3" />
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setSteps([])}
                    aria-label="Delete profile"
                    title="Delete profile"
                    className="flex size-6 items-center justify-center rounded-[4px] border border-[var(--signal-record-border)] bg-[#231619] text-[#f87171] transition-colors hover:bg-[#2f1a1f]"
                  >
                    <TrashIcon className="size-3" />
                  </button>
                </div>
              </div>

              {/* Transport Controls: Rec [F6], Play [F7], Stop [F8] */}
              <div className="grid grid-cols-3 gap-1.5 rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2">
                <button
                  type="button"
                  onClick={() => setMacroState((s) => (s === "rec" ? "idle" : "rec"))}
                  aria-pressed={macroState === "rec"}
                  className={`rounded-[5px] border py-1.5 font-sans text-[11px] font-medium transition-colors ${
                    macroState === "rec"
                      ? "border-[var(--signal-record-border)] bg-[var(--signal-record-dim)] text-[#fca5a5]"
                      : "border-[var(--border-subtle)] bg-[#20232b] text-[#eceef2] hover:bg-[#272b34]"
                  }`}
                >
                  Rec [{hotkeys.rec}]
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (steps.length === 0) setSteps([...INITIAL_STEPS]);
                    setMacroState((s) => (s === "play" ? "idle" : "play"));
                  }}
                  aria-pressed={macroState === "play"}
                  className={`rounded-[5px] border py-1.5 font-sans text-[11px] font-medium transition-colors ${
                    macroState === "play"
                      ? "border-signal-active bg-[#17362b] text-signal-active"
                      : "border-[#10b981]/25 bg-[#12241e] text-[#10b981] hover:bg-[#162d25]"
                  }`}
                >
                  Play [{hotkeys.play}]
                </button>
                <button
                  type="button"
                  onClick={() => setMacroState("idle")}
                  className="rounded-[5px] border border-[var(--border-subtle)] bg-[#1a1c22] py-1.5 font-sans text-[11px] font-medium text-[#8a91a0] transition-colors hover:border-[var(--border-strong)] hover:text-[#eceef2]"
                >
                  Stop [{hotkeys.stop}]
                </button>
              </div>

              {/* Loops / Speed / Modifiers */}
              <div className="rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2 text-[11px]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="text-[#8a91a0]">{t.loopsLabel}</span>
                    <input
                      type="text"
                      inputMode="numeric"
                      aria-label="Loops count"
                      value={loops}
                      disabled={infiniteLoops}
                      onChange={(e) => setLoops(e.target.value)}
                      className="w-10 rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-1.5 py-0.5 text-center font-mono text-[11px] tabular-nums text-[#eceef2] disabled:opacity-40 focus:outline-none"
                    />
                    <MiniSwitch
                      checked={infiniteLoops}
                      onToggle={() => setInfiniteLoops((v) => !v)}
                      label="Infinite loops"
                    />
                    <span className="font-mono text-xs text-[#8a91a0]">∞</span>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <span className="text-[#8a91a0]">{t.speedLabel}</span>
                    <input
                      type="text"
                      aria-label="Playback speed"
                      value={speed}
                      onChange={(e) => setSpeed(e.target.value)}
                      className="w-12 rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-1.5 py-0.5 text-center font-mono text-[11px] tabular-nums text-[#eceef2] focus:outline-none"
                    />
                    <span className="font-mono text-[#8a91a0]">x</span>
                  </div>
                </div>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  {[
                    { label: "±15%", val: jitterEnabled, toggle: () => setJitterEnabled((v) => !v) },
                    { label: "Mouse", val: mouseEnabled, toggle: () => setMouseEnabled((v) => !v) },
                    { label: "Rel.", val: relCoords, toggle: () => setRelCoords((v) => !v) },
                    { label: "Smooth", val: smoothBezier, toggle: () => setSmoothBezier((v) => !v) },
                  ].map((item) => (
                    <div key={item.label} className="flex items-center gap-1.5">
                      <MiniSwitch checked={item.val} onToggle={item.toggle} label={item.label} />
                      <span className="text-[11px] text-[#cbd0da]">{item.label}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Steps Table & Bottom Toolbar */}
              <div className="flex flex-1 flex-col justify-between overflow-hidden rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d]">
                <div>
                  <div className="grid grid-cols-[20px_70px_1fr_44px] border-b border-[var(--border-subtle)] bg-[#1b1d23] px-2 py-1.5 font-mono text-[9px] font-semibold uppercase tracking-[0.05em] text-[#8a91a0] sm:grid-cols-[24px_82px_1fr_54px] sm:px-2.5">
                    <span>#</span>
                    <span>{t.colAction}</span>
                    <span>{t.colParams}</span>
                    <span className="text-right">{t.colDelay}</span>
                  </div>

                  <div className="min-h-[144px] bg-[#111215]">
                    {steps.length === 0 ? (
                      <div className="flex h-[144px] items-center justify-center px-3 text-center font-mono text-[11px] text-[#585e6b]">
                        {t.emptyTableHint}
                      </div>
                    ) : (
                      <div className="divide-y divide-[var(--border-subtle)] font-mono text-[10px] tabular-nums">
                        {steps.map((step, idx) => {
                          const isSelected = step.id === selectedStepId;
                          const isPlayingRow = macroState === "play" && idx === playStepIdx;
                          return (
                            <button
                              key={step.id}
                              type="button"
                              onClick={() => {
                                setSelectedStepId(step.id);
                                setDelayInput(step.delay.replace(".", ","));
                              }}
                              className={`grid w-full grid-cols-[20px_70px_1fr_44px] items-center px-2 py-2 text-left transition-colors sm:grid-cols-[24px_82px_1fr_54px] sm:px-2.5 ${
                                isPlayingRow
                                  ? "bg-[#152d24] text-signal-active"
                                  : isSelected
                                    ? "bg-[#1e2128] text-[#eceef2]"
                                    : "text-[#cbd0da] hover:bg-[#17191f]"
                              }`}
                            >
                              <span className={isPlayingRow ? "text-signal-active" : "text-[#585e6b]"}>
                                {idx + 1}
                              </span>
                              <span className="truncate font-medium">{step.action}</span>
                              <span className="truncate text-[#8a91a0]">{step.params}</span>
                              <span className="text-right text-[#8a91a0]">{step.delay}</span>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </div>

                {/* Bottom Step Toolbar */}
                <div className="border-t border-[var(--border-subtle)] bg-[#16181d] p-2">
                  <div className="flex flex-wrap items-center gap-1">
                    <span className="text-[10px] text-[#8a91a0]">{t.delLabel}</span>
                    <input
                      type="text"
                      aria-label="Step delay"
                      value={delayInput}
                      onChange={(e) => setDelayInput(e.target.value)}
                      className="w-[52px] rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-1.5 py-1 text-center font-mono text-[10px] tabular-nums text-[#eceef2] focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        const clean = delayInput.replace(",", ".");
                        setSteps((prev) =>
                          prev.map((s) =>
                            s.id === selectedStepId ? { ...s, delay: clean } : s
                          )
                        );
                      }}
                      className="rounded-[4px] border border-[var(--border-subtle)] bg-[#22252c] px-2 py-1 text-[10px] font-medium text-[#eceef2] hover:bg-[#2a2e37]"
                    >
                      {t.applyBtn}
                    </button>
                    <button
                      type="button"
                      aria-label="Move step up"
                      onClick={() => {
                        setSteps((prev) => {
                          const idx = prev.findIndex((s) => s.id === selectedStepId);
                          if (idx <= 0) return prev;
                          const copy = [...prev];
                          [copy[idx - 1], copy[idx]] = [copy[idx], copy[idx - 1]];
                          return copy;
                        });
                      }}
                      className="flex size-6 items-center justify-center rounded-[4px] border border-[var(--border-subtle)] bg-[#1e2027] text-[#cbd0da] hover:bg-[#262932]"
                    >
                      <ArrowUpIcon className="size-3" />
                    </button>
                    <button
                      type="button"
                      aria-label="Move step down"
                      onClick={() => {
                        setSteps((prev) => {
                          const idx = prev.findIndex((s) => s.id === selectedStepId);
                          if (idx < 0 || idx >= prev.length - 1) return prev;
                          const copy = [...prev];
                          [copy[idx], copy[idx + 1]] = [copy[idx + 1], copy[idx]];
                          return copy;
                        });
                      }}
                      className="flex size-6 items-center justify-center rounded-[4px] border border-[var(--border-subtle)] bg-[#1e2027] text-[#cbd0da] hover:bg-[#262932]"
                    >
                      <ArrowDownIcon className="size-3" />
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        const nextId = (steps.reduce((m, s) => Math.max(m, s.id), 0) || 0) + 1;
                        setSteps((prev) => [
                          ...prev,
                          {
                            id: nextId,
                            action: "Key Press",
                            params: "SPACE (scan 0x39)",
                            delay: delayInput.replace(",", "."),
                          },
                        ]);
                        setSelectedStepId(nextId);
                      }}
                      className="rounded-[4px] border border-[var(--border-subtle)] bg-[#22252c] px-2 py-1 text-[10px] font-medium text-[#eceef2] hover:bg-[#2a2e37]"
                    >
                      {t.addStepBtn}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        const nextId = (steps.reduce((m, s) => Math.max(m, s.id), 0) || 0) + 1;
                        setSteps((prev) => [
                          ...prev,
                          {
                            id: nextId,
                            action: "Find Image",
                            params: "prompt_e.png (92%)",
                            delay: "0.050",
                          },
                        ]);
                        setSelectedStepId(nextId);
                      }}
                      className="rounded-[4px] border border-[var(--border-subtle)] bg-[#22252c] px-2 py-1 text-[10px] font-medium text-[#eceef2] hover:bg-[#2a2e37]"
                    >
                      {t.addImgBtn}
                    </button>
                    <span className="ml-auto rounded-[4px] border border-[var(--border-subtle)] bg-[#1a1c22] px-1.5 py-1 font-mono text-[10px] tabular-nums text-[#8a91a0]">
                      {steps.length} {t.stpUnit}
                    </span>
                  </div>

                  <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1.5">
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          setSteps((prev) =>
                            prev.map((s) => ({
                              ...s,
                              delay: Math.max(0.01, Number(s.delay) * 0.85).toFixed(3),
                            }))
                          )
                        }
                        className="rounded-[4px] border border-[var(--border-subtle)] bg-[#20232b] px-2.5 py-1 text-[10px] font-medium text-[#eceef2] hover:bg-[#282c36]"
                      >
                        {t.scaleDelaysBtn}
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setSteps((prev) => prev.filter((s, i) => i === 0 || Number(s.delay) >= 0.05))
                        }
                        className="rounded-[4px] border border-[var(--border-subtle)] bg-[#20232b] px-2.5 py-1 text-[10px] font-medium text-[#eceef2] hover:bg-[#282c36]"
                      >
                        {t.pruneBtn}
                      </button>
                      {macroToast && (
                        <span className="font-mono text-[9px] text-signal-active">
                          {macroToast}
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          setSteps((prev) => {
                            const next = prev.filter((s) => s.id !== selectedStepId);
                            if (next[0]) setSelectedStepId(next[0].id);
                            return next;
                          });
                        }}
                        className="rounded-[4px] border border-[var(--border-subtle)] bg-[#20232b] px-2.5 py-1 text-[10px] font-medium text-[#eceef2] hover:bg-[#282c36]"
                      >
                        {t.deleteBtn}
                      </button>
                      <button
                        type="button"
                        onClick={() => setSteps([])}
                        className="rounded-[4px] border border-[var(--signal-record-border)] bg-[#231619] px-2.5 py-1 text-[10px] font-medium text-[#f87171] hover:bg-[#2f1a1f]"
                      >
                        {t.clearBtn}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Screen 3: Utilities */}
          {activeId === "autoclicker-watchdog" && (
            <div className="flex flex-1 flex-col gap-3">
              {/* Autoclicker / Hold Engine */}
              <div className="rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.06em] text-[#8a91a0]">
                    {t.autoclickerTitle}
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="rounded-[4px] border border-[var(--border-subtle)] bg-[#20232b] px-3 py-0.5 font-mono text-[10px] font-semibold text-[#eceef2]">
                      F5
                    </span>
                    <MiniSwitch
                      checked={clickerEnabled}
                      onToggle={() => setClickerEnabled((v) => !v)}
                      label={t.autoclickerTitle}
                    />
                  </div>
                </div>

                <div className="mt-3 flex items-center gap-2 text-[11px]">
                  <span className="shrink-0 text-[#8a91a0]">{t.buttonLabel}</span>
                  <select
                    aria-label={t.buttonLabel}
                    value={clickButton}
                    onChange={(e) => setClickButton(e.target.value)}
                    className="w-full rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-2.5 py-1.5 font-sans text-[11px] text-[#eceef2] focus:border-[var(--border-active)] focus:outline-none"
                  >
                    <option value="LMB (Left)">LMB (Left)</option>
                    <option value="RMB (Right)">RMB (Right)</option>
                    <option value="MMB (Middle)">MMB (Middle)</option>
                    <option value="Space">Space</option>
                  </select>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <div className="inline-flex rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] p-0.5">
                    {(["spam", "hold"] as const).map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setClickEngineMode(m)}
                        aria-pressed={clickEngineMode === m}
                        className={`rounded-[3px] px-2.5 py-1 text-[11px] font-medium transition-colors ${
                          clickEngineMode === m
                            ? "bg-[#252830] text-[#eceef2]"
                            : "text-[#8a91a0] hover:text-[#eceef2]"
                        }`}
                      >
                        {m === "spam" ? t.spam : t.hold}
                      </button>
                    ))}
                  </div>

                  <div className="flex items-center gap-1.5">
                    <input
                      type="text"
                      inputMode="numeric"
                      aria-label="Click min ms"
                      value={clickMinMs}
                      onChange={(e) => setClickMinMs(e.target.value)}
                      className="w-11 rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-1.5 py-1 text-center font-mono text-[11px] tabular-nums text-[#eceef2] focus:outline-none"
                    />
                    <span className="text-[#585e6b]">—</span>
                    <div className="flex items-center rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-1.5 py-1">
                      <input
                        type="text"
                        inputMode="numeric"
                        aria-label="Click max ms"
                        value={clickMaxMs}
                        onChange={(e) => setClickMaxMs(e.target.value)}
                        className="w-7 bg-transparent text-center font-mono text-[11px] tabular-nums text-[#eceef2] focus:outline-none"
                      />
                      <span className="font-mono text-[10px] text-[#8a91a0]">ms</span>
                    </div>
                  </div>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <div className="inline-flex rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] p-0.5">
                    {(["toggle", "hold"] as const).map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setClickTriggerMode(m)}
                        aria-pressed={clickTriggerMode === m}
                        className={`rounded-[3px] px-2.5 py-1 text-[11px] font-medium transition-colors ${
                          clickTriggerMode === m
                            ? "bg-[#252830] text-[#eceef2]"
                            : "text-[#8a91a0] hover:text-[#eceef2]"
                        }`}
                      >
                        {m === "toggle" ? t.toggleMode : t.holdMode}
                      </button>
                    ))}
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-[11px] text-[#cbd0da]">{t.robloxOnly}</span>
                    <MiniSwitch
                      checked={robloxOnly}
                      onToggle={() => setRobloxOnly((v) => !v)}
                      label={t.robloxOnly}
                    />
                  </div>
                </div>
              </div>

              {/* Auto-Reconnect (Watchdog) */}
              <div className="flex flex-1 flex-col justify-between rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-3">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.06em] text-[#8a91a0]">
                      {t.watchdogTitle}
                    </span>
                    <MiniSwitch
                      checked={watchdogEnabled}
                      onToggle={() => setWatchdogEnabled((v) => !v)}
                      label={t.watchdogTitle}
                    />
                  </div>

                  <div className="mt-3 flex items-center justify-between gap-2 text-[11px]">
                    <span className="text-[#cbd0da]">{t.relaunchLabel}</span>
                    <MiniSwitch
                      checked={autoRelaunch}
                      onToggle={() => setAutoRelaunch((v) => !v)}
                      label={t.relaunchLabel}
                    />
                  </div>

                  <div className="mt-2.5 flex items-center gap-2 text-[11px]">
                    <span className="shrink-0 text-[#8a91a0]">URL:</span>
                    <input
                      type="text"
                      aria-label="VIP server URL"
                      value={vipUrl}
                      onChange={(e) => setVipUrl(e.target.value)}
                      placeholder="https://www.roblox.com/games/... or roblox://"
                      className="min-w-0 flex-1 rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-2.5 py-1.5 font-sans text-[11px] text-[#eceef2] placeholder:text-[#585e6b] focus:border-[var(--border-active)] focus:outline-none"
                    />
                  </div>

                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <div className="flex items-center gap-1.5">
                      <span className="text-[#8a91a0]">{t.loadDelayLabel}</span>
                      <div className="flex items-center rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-2 py-1">
                        <input
                          type="text"
                          inputMode="numeric"
                          aria-label={t.loadDelayLabel}
                          value={loadDelay}
                          onChange={(e) => setLoadDelay(e.target.value)}
                          className="w-6 bg-transparent text-center font-mono text-[11px] tabular-nums text-[#eceef2] focus:outline-none"
                        />
                        <span className="font-mono text-[10px] text-[#8a91a0]">
                          {t.secUnit}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <span className="text-[11px] text-[#cbd0da]">{t.softClickLabel}</span>
                      <MiniSwitch
                        checked={softClickReconnect}
                        onToggle={() => setSoftClickReconnect((v) => !v)}
                        label={t.softClickLabel}
                      />
                    </div>
                  </div>

                  <div className="mt-2.5 flex items-center justify-between gap-2 text-[11px]">
                    <span className="text-[#cbd0da]">{t.autoStartAfk}</span>
                    <MiniSwitch
                      checked={autoStartAfk}
                      onToggle={() => setAutoStartAfk((v) => !v)}
                      label={t.autoStartAfk}
                    />
                  </div>

                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <div className="flex min-w-0 flex-1 items-center gap-1.5">
                      <span className="shrink-0 text-[#cbd0da]">{t.autoStartMacro}</span>
                      <select
                        aria-label={t.autoStartMacro}
                        value={autoStartMacroProfile}
                        onChange={(e) => setAutoStartMacroProfile(e.target.value)}
                        className="min-w-[84px] flex-1 rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] px-2 py-1 text-[11px] text-[#eceef2] focus:outline-none"
                      >
                        <option value="(current)">{t.currentOption}</option>
                        <option value="obby_farm_4k.json">obby_farm_4k.json</option>
                        <option value="bee_swarm_loop.json">bee_swarm_loop.json</option>
                      </select>
                    </div>
                    <MiniSwitch
                      checked={autoStartMacro}
                      onToggle={() => setAutoStartMacro((v) => !v)}
                      label={t.autoStartMacro}
                    />
                  </div>
                </div>

                <p
                  className={`mt-3 font-mono text-[10px] ${
                    watchdogEnabled ? "text-signal-active" : "text-[#585e6b]"
                  }`}
                >
                  {watchdogEnabled ? t.watchdogActive : t.watchdogDisabled}
                </p>
              </div>
            </div>
          )}

          {/* Screen 4: Settings */}
          {activeId === "settings-hotkeys" && (
            <div className="flex flex-1 flex-col gap-2">
              {/* GLOBAL HOTKEYS */}
              <div className="rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.06em] text-[#8a91a0]">
                    {t.globalHotkeysTitle}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setHotkeys({ rec: "F6", play: "F7", stop: "F8", afk: "F10" });
                      setRebindingKey(null);
                    }}
                    className="rounded-[4px] border border-[var(--border-subtle)] bg-[#20232b] px-2.5 py-0.5 text-[10px] font-medium text-[#cbd0da] hover:bg-[#282c36] hover:text-[#eceef2]"
                  >
                    {t.resetBtn}
                  </button>
                </div>

                <div className="mt-2 space-y-1.5 text-[11px]">
                  {(
                    [
                      { slot: "rec", label: t.hotkeyLabels.rec },
                      { slot: "play", label: t.hotkeyLabels.play },
                      { slot: "stop", label: t.hotkeyLabels.stop },
                      { slot: "afk", label: t.hotkeyLabels.afk },
                    ] as const
                  ).map(({ slot, label }) => {
                    const listening = rebindingKey === slot;
                    return (
                      <div key={slot} className="flex items-center justify-between gap-2">
                        <span className="text-[#eceef2]">{label}</span>
                        <button
                          type="button"
                          onClick={() => setRebindingKey(listening ? null : slot)}
                          onKeyDown={(e) => handleHotkeyCapture(e, slot)}
                          className={`min-w-[68px] sm:min-w-[84px] rounded-[4px] border px-2 py-0.5 text-center font-mono text-[10px] font-semibold transition-colors ${
                            listening
                              ? "border-signal-active bg-[var(--signal-active-dim)] text-signal-active"
                              : "border-[var(--border-subtle)] bg-[#20232b] text-[#eceef2] hover:border-[var(--border-strong)]"
                          }`}
                        >
                          {listening ? t.hotkeyListening : hotkeys[slot]}
                        </button>
                      </div>
                    );
                  })}
                </div>
                <p className="mt-1.5 font-sans text-[10px] text-[#585e6b]">
                  {t.hotkeyHint}
                </p>
              </div>

              {/* WINDOW & SYSTEM TRAY */}
              <div className="rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2.5">
                <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.06em] text-[#8a91a0]">
                  {t.windowTrayTitle}
                </span>
                <div className="mt-2 space-y-1.5 text-[11px]">
                  {[
                    {
                      label: t.alwaysOnTop,
                      val: alwaysOnTop,
                      toggle: () => setAlwaysOnTop((v) => !v),
                    },
                    {
                      label: t.minimizeOnClose,
                      val: minimizeOnClose,
                      toggle: () => setMinimizeOnClose((v) => !v),
                    },
                    {
                      label: t.startMinimized,
                      val: startMinimized,
                      toggle: () => setStartMinimized((v) => !v),
                    },
                    {
                      label: t.miniHud,
                      val: miniHud,
                      toggle: () => setMiniHud((v) => !v),
                    },
                  ].map((row) => (
                    <div key={row.label} className="flex items-center justify-between gap-2">
                      <span className="text-[#eceef2]">{row.label}</span>
                      <MiniSwitch checked={row.val} onToggle={row.toggle} label={row.label} />
                    </div>
                  ))}
                </div>
              </div>

              {/* SYSTEM & BEHAVIOR */}
              <div className="rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2.5">
                <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.06em] text-[#8a91a0]">
                  {t.systemBehaviorTitle}
                </span>
                <div className="mt-2 space-y-1.5 text-[11px]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[#eceef2]">{t.onlyWhenActive}</span>
                    <MiniSwitch
                      checked={onlyWhenActive}
                      onToggle={() => setOnlyWhenActive((v) => !v)}
                      label={t.onlyWhenActive}
                    />
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[#eceef2]">{t.startWithWindows}</span>
                    <MiniSwitch
                      checked={startWithWindows}
                      onToggle={() => setStartWithWindows((v) => !v)}
                      label={t.startWithWindows}
                    />
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[#eceef2]">{t.interfaceLang}</span>
                    <div
                      role="group"
                      aria-label={t.interfaceLang}
                      className="inline-flex rounded-[4px] border border-[var(--border-subtle)] bg-[#111215] p-0.5 font-mono text-[10px]"
                    >
                      {(["ru", "en"] as const).map((langOpt) => {
                        const active = locale === langOpt;
                        return (
                          <button
                            key={langOpt}
                            type="button"
                            onClick={() => setLocale(langOpt)}
                            aria-pressed={active}
                            className={`rounded-[3px] px-2.5 py-0.5 font-semibold uppercase transition-colors ${
                              active
                                ? "bg-[#252830] text-[#eceef2]"
                                : "text-[#8a91a0] hover:text-[#eceef2]"
                            }`}
                          >
                            {langOpt.toUpperCase()}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
                <p className="mt-2 truncate font-mono text-[10px] text-[#585e6b]">
                  DATA: C:\Users\User\Documents\Roblox
                </p>
              </div>

              {/* ABOUT & UPDATES */}
              <div className="rounded-[6px] border border-[var(--border-subtle)] bg-[#16181d] p-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.06em] text-[#8a91a0]">
                    {t.aboutTitle}
                  </span>
                  <span className="rounded-[4px] border border-[var(--border-subtle)] bg-[#20232b] px-2 py-0.5 font-mono text-[10px] text-[#cbd0da]">
                    {APP_VERSION}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <span
                    className={`truncate ${
                      updateStatus === "latest" ? "text-signal-active" : "text-[#8a91a0]"
                    }`}
                  >
                    {updateStatus === "idle"
                      ? t.updatesNotChecked
                      : updateStatus === "checking"
                        ? t.updatesChecking
                        : t.updatesUpToDate}
                  </span>
                  <button
                    type="button"
                    onClick={handleCheckUpdates}
                    className="shrink-0 rounded-[4px] border border-[var(--border-subtle)] bg-[#20232b] px-2.5 py-1 text-[10px] font-medium text-[#eceef2] transition-colors hover:border-[var(--border-strong)] hover:bg-[#282c36]"
                  >
                    {t.checkUpdatesBtn}
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Bottom 4-Dot Pagination Bar (Synced with Left Feature Tabs) */}
          <div className="mt-2.5 flex items-center justify-center gap-3 pt-1">
            <button
              type="button"
              onClick={onStepPrev}
              aria-label={prevScreenAria}
              className="flex size-5 items-center justify-center rounded-[4px] text-[#585e6b] transition-colors hover:bg-[#1e2027] hover:text-[#eceef2]"
            >
              <ChevronLeftIcon className="size-3" />
            </button>

            <div className="flex items-center gap-1.5" role="group" aria-label="Window screens">
              {screens.map((screen) => {
                const current = screen.id === activeId;
                return (
                  <button
                    key={screen.id}
                    type="button"
                    aria-current={current ? "page" : undefined}
                    aria-label={screen.label}
                    title={screen.label}
                    onClick={() => onSelectScreen(screen.id)}
                    className={`h-1.5 rounded-full transition-all duration-150 ${
                      current
                        ? "w-5 bg-[#eceef2]"
                        : "w-1.5 bg-[#464b57] hover:bg-[#8a91a0]"
                    }`}
                  />
                );
              })}
            </div>

            <button
              type="button"
              onClick={onStepNext}
              aria-label={nextScreenAria}
              className="flex size-5 items-center justify-center rounded-[4px] text-[#585e6b] transition-colors hover:bg-[#1e2027] hover:text-[#eceef2]"
            >
              <ChevronRightIcon className="size-3" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
