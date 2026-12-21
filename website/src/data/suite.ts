export const RELEASES_URL =
  "https://github.com/LolGOL/RobloxMacroSuite/releases";
export const VC_REDIST_URL = "https://aka.ms/vc14/vc_redist.x64.exe";
export const SITE_URL = "https://roblox-macro-suite.vercel.app/";
export const REPO_URL = "https://github.com/LolGOL/RobloxMacroSuite";
export const APP_VERSION = "v1.4.5";

export type Locale = "en" | "ru";

export type FeatureId =
  | "anti-afk"
  | "macro-bezier"
  | "autoclicker-watchdog"
  | "settings-hotkeys";

export interface FeatureSpec {
  id: FeatureId;
  tabLabel: string;
  hotkey: string;
  eyebrow: string;
  title: string;
  summary: string;
  bullets: readonly string[];
  metrics: readonly { label: string; value: string }[];
}

export interface HotkeyItem {
  key: string;
  action: string;
}

export interface RequirementRow {
  label: string;
  value: string;
  detail: string;
}

export interface ChangelogRelease {
  version: string;
  date: string;
  tag: string;
  title: string;
  defaultOpen?: boolean;
  changes: readonly string[];
}

export interface SiteCopy {
  meta: {
    title: string;
    description: string;
  };
  skipLink: string;
  nav: {
    ariaLabel: string;
    features: string;
    requirements: string;
    changelog: string;
  };
  header: {
    downloadShort: string;
    langToggleAria: string;
  };
  hero: {
    badgeArch: string;
    title: string;
    subtitleBefore: string;
    subtitleAccent: string;
    subtitleMiddle: string;
    subtitleCode: string;
    subtitleAfter: string;
    ctaDownload: string;
    ctaExplore: string;
    footnote: string;
    telemetry: readonly { label: string; value: string }[];
  };
  featuresSection: {
    eyebrow: string;
    title: string;
    subtitle: string;
    tablistAriaLabel: string;
    windowTag: string;
    uiThemeTag: string;
    prevScreenAria: string;
    nextScreenAria: string;
    features: readonly FeatureSpec[];
  };
  requirementsSection: {
    eyebrow: string;
    title: string;
    subtitleBefore: string;
    subtitleCode: string;
    subtitleAfter: string;
    envHeader: string;
    requirements: readonly RequirementRow[];
    hotkeysHeader: string;
    hotkeysNote: string;
    hotkeys: readonly HotkeyItem[];
    privacy: string;
    updates: string;
    rules: string;
    runtimeLink: string;
    smartscreenTitle: string;
    smartscreenBefore: string;
    smartscreenAction: string;
    smartscreenMid: string;
    smartscreenAfter: string;
  };
  changelogSection: {
    eyebrow: string;
    title: string;
    expandAll: string;
    collapseAll: string;
    releases: readonly ChangelogRelease[];
  };
  footer: {
    tagline: string;
    disclaimer: string;
    download: string;
    github: string;
    backToTop: string;
  };
}

export const SITE_COPY: Record<Locale, SiteCopy> = {
  en: {
    meta: {
      title: `RobloxMacroSuite ${APP_VERSION} — Roblox Macro Recorder for Windows`,
      description:
        "Record and edit Roblox macros on Windows. Reuse profiles, wait for screen images or colors, and monitor disconnects with Watchdog.",
    },
    skipLink: "Skip to main content",
    nav: {
      ariaLabel: "Primary navigation",
      features: "Features",
      requirements: "Requirements",
      changelog: "Changelog",
    },
    header: {
      downloadShort: "Releases",
      langToggleAria: "Switch site language",
    },
    hero: {
      badgeArch: "Windows 10 & 11 • External WinAPI",
      title: "External Roblox automation without the noise.",
      subtitleBefore: "A lightweight desktop utility in the dark ",
      subtitleAccent: "Calm Obsidian",
      subtitleMiddle:
        " interface: smart Anti-AFK, macro recording with Smooth Bezier paths and relative coordinates, autoclicker, and VIP-Watchdog. Simulates input via ",
      subtitleCode: "SendInput",
      subtitleAfter: " with zero memory reads.",
      ctaDownload: "Release history",
      ctaExplore: "Explore modules & live UI",
      footnote: "Portable PyInstaller build • Source available on GitHub • EN / RU",
      telemetry: [
        { label: "INPUT", value: "WinAPI SendInput" },
        { label: "WINDOW COORDS", value: "0.0–1.0 (1080p / 2K / 4K)" },
        { label: "TEMPLATE MATCHING", value: "numpy + Region Snipper" },
        { label: "GLOBAL HOTKEYS", value: "F6 / F7 / F8 / F9 / F10" },
      ],
    },
    featuresSection: {
      eyebrow: "01 // AUTOMATION MODULES",
      title: "Four screens. One compact window.",
      subtitle:
        "Try the interactive preview. Its timers, logs and update results are simulated. It never controls your desktop.",
      tablistAriaLabel: "RobloxMacroSuite core modules",
      windowTag: "412×576 FRAMELESS",
      uiThemeTag: "Calm Obsidian UI",
      prevScreenAria: "Previous window screen",
      nextScreenAria: "Next window screen",
      features: [
        {
          id: "anti-afk",
          tabLabel: "Anti-AFK & Mini-HUD",
          hotkey: "F10",
          eyebrow: "20-MINUTE ACTIVITY TIMER",
          title: "Smart Anti-AFK without robotic jumps",
          summary:
            "Tracks the 20-minute Roblox idle timeout with randomized 15–180s presets, auto-focus recovery, custom key pools, and an optional Mini-HUD overlay.",
          bullets: [
            "3 activity modes: Random, Ping-Pong, and Zoom",
            "Sends hardware scan codes only when Roblox is active or auto-focused",
            "Live session countdown, presets (Jump / Farm / Ping), and event log",
          ],
          metrics: [
            { label: "Kick timeout", value: "20:00" },
            { label: "Default interval", value: "45–150 s" },
            { label: "Hotkey", value: "F10" },
          ],
        },
        {
          id: "macro-bezier",
          tabLabel: "Macros & Smooth Bezier",
          hotkey: "F6 / F7",
          eyebrow: "ADAPTIVE PROFILES 1080P — 4K",
          title: "Step recorder, Bezier paths & image match",
          summary:
            "Relative client-area coordinates (0.0–1.0), Smooth Bezier mouse curves with ±15% timing jitter, step table editing, and Region Snipper for QTE.",
          bullets: [
            "Accurate GetClientRect + ClientToScreen scaling across 1080p, 2K, and 4K",
            "Template image search step (+ Img) with numpy matching and Turbo mode",
            "Portable .json profiles with base64 templates and inline delay tuning",
          ],
          metrics: [
            { label: "Coordinates", value: "0.0–1.0" },
            { label: "Trajectory", value: "Bezier + Jitter" },
            { label: "Rec / Play", value: "F6 / F7" },
          ],
        },
        {
          id: "autoclicker-watchdog",
          tabLabel: "Utilities & VIP-Watchdog",
          hotkey: "F9",
          eyebrow: "CLICKS & RECONNECTS",
          title: "Autoclicker engine & crash auto-reconnect",
          summary:
            "Spam and Hold engine for LMB/RMB with randomized ms intervals, paired with Watchdog monitoring for 267/277/278/279/529 disconnects and VIP relaunch.",
          bullets: [
            "45–85 ms jittered clicker with Toggle or Hold-to-run and Roblox-only filter",
            "Automatic RobloxPlayerBeta.exe relaunch via roblox:// private server URI",
            "Resumes Anti-AFK and selected macro profile after map load delay",
          ],
          metrics: [
            { label: "Error codes", value: "267 / 277 / 278 / 279 / 529" },
            { label: "Click delay", value: "45–85 ms" },
            { label: "Hotkey", value: "F9" },
          ],
        },
        {
          id: "settings-hotkeys",
          tabLabel: "Settings, Hotkeys & Tray",
          hotkey: "F8",
          eyebrow: "CUSTOMIZATION & SYSTEM TRAY",
          title: "Global hotkeys, Mini-HUD & one-click updates",
          summary:
            "Rebind F6, F7, F8 and F10, pin the frameless window on top, minimize to system tray, switch EN/RU live, and check GitHub Releases for updates.",
          bullets: [
            "Click-to-rebind global keycaps with instant Reset to defaults",
            "Always on Top pin, minimize-to-tray on close, and Windows startup (HKCU)",
            "Built-in GitHub Releases updater and portable data directory",
          ],
          metrics: [
            { label: "Languages", value: "EN / RU" },
            { label: "Stop All", value: "F8" },
            { label: "Version", value: APP_VERSION },
          ],
        },
      ],
    },
    requirementsSection: {
      eyebrow: "02 // SYSTEM REQUIREMENTS & ARCHITECTURE",
      title: "Windows 10 / 11 with zero bloat",
      subtitleBefore: "Runs from a single portable ",
      subtitleCode: "RobloxMacroSuite.exe",
      subtitleAfter: " or directly from Python 3.14.6 source.",
      envHeader: "Runtime environment",
      requirements: [
        {
          label: "Operating System",
          value: "Windows 10 / 11 (64-bit)",
          detail: "Native input via standard Windows API (SendInput)",
        },
        {
          label: "Distribution",
          value: "Portable .exe",
          detail: "Python is bundled. Install the Microsoft Visual C++ Redistributable (x64).",
        },
        {
          label: "Input Architecture",
          value: "WinAPI SendInput",
          detail: "Zero DLL injection, zero client memory reading or patching",
        },
        {
          label: "Run from Source",
          value: "Python 3.14.6 • PySide6",
          detail: "Install requirements.txt and run main.py. PyInstaller builds the EXE.",
        },
      ],
      hotkeysHeader: "Global Hotkeys",
      hotkeysNote: "Change F9 in Utilities and the rest in Settings",
      hotkeys: [
        { key: "F9", action: "Toggle or hold Autoclicker" },
        { key: "F6", action: "Start / stop macro recording" },
        { key: "F7", action: "Play the active macro" },
        { key: "F8", action: "Stop all active tasks" },
        { key: "F10", action: "Start / stop Anti-AFK" },
      ],
      privacy:
        "Global keyboard and mouse hooks detect shortcuts and record input. Playback simulates input. Screen checks sample pixels, and captured templates can remain in profiles. Keep config.json and profiles private. They live beside the EXE or under %APPDATA%\\RobloxMacroSuite if that folder is read-only.",
      updates:
        "Manual update checks contact GitHub Releases. The updater downloads over HTTPS. Starting with v1.4.6, it requires SHA-256 and keeps a recovery copy. Bounded local diagnostics omit recorded input and profile contents. Watchdog reads local Roblox logs and can restart the client to reconnect.",
      rules: "Check Roblox and experience rules before automating. Unattended play can lead to account penalties.",
      runtimeLink: "Install Microsoft Visual C++ Redistributable (x64)",
      smartscreenTitle: "Before you run the EXE",
      smartscreenBefore:
        "Update from v1.4.4 manually. When v1.4.6 is published, use a manual upgrade from v1.4.5 as well. Back up the old EXE and profiles, then compare the release checksum with ",
      smartscreenAction: "Get-FileHash .\\RobloxMacroSuite.exe -Algorithm SHA256",
      smartscreenMid: ". Only run the ",
      smartscreenAfter:
        " if the hash matches and you trust the source. A checksum cannot identify the publisher.",
    },
    changelogSection: {
      eyebrow: "03 // RELEASE HISTORY",
      title: "Changelog",
      expandAll: "Expand all",
      collapseAll: "Collapse all",
      releases: [
        {
          version: APP_VERSION,
          date: "2026-12-12",
          tag: "Manual update",
          title: "System Visual C++ Runtime",
          defaultOpen: true,
          changes: [
            "Install the Microsoft Visual C++ Redistributable (x64) before replacing the v1.4.4 EXE.",
            "Added third-party notices and an LGPL relinking kit.",
          ],
        },
        {
          version: "v1.4.4",
          date: "2026-12-12",
          tag: "Maintenance",
          title: "Auto-update restart fix",
          changes: [
            "Restarted the updated EXE with its own PyInstaller extraction directory.",
          ],
        },
        {
          version: "v1.4.3",
          date: "2026-12-12",
          tag: "Maintenance",
          title: "Window pinning, input cleanup & update integrity",
          changes: [
            "Changed Always on Top through native Windows Z-order to prevent flicker.",
            "Retried failed key and mouse button releases during macro cleanup.",
            "Required HTTPS for updates and added SHA-256 verification and release checksums.",
          ],
        },
        {
          version: "v1.4.2",
          date: "2026-12-03",
          tag: "Stability",
          title: "Stability, thread safety & WinAPI performance",
          changes: [
            "Fixed Watchdog soft-reconnect click crash, Anti-AFK hotkey rebinding, and Hold → Toggle autoclicker hold release.",
            "Routed Watchdog resume callbacks safely to the main Qt thread, guarded shared state with _state_lock, and restored active autoclicker on reconnect.",
            "Moved heavy EnumWindows calls out of the low-level mouse hook into a 150 ms cache, avoided full process snapshots on foreground checks, and closed dangling inputs on recorder stop / step errors.",
          ],
        },
        {
          version: "v1.4.1",
          date: "2026-12-01",
          tag: "Vision & Coords",
          title: "Relative coordinates, Region Snipper & auto-updater",
          changes: [
            "Relative client-area coordinates (0.0–1.0) via GetClientRect + ClientToScreen so profiles stay portable across 1080p, 2K, and 4K.",
            "Built-in Region Snipper and numpy template matching with Turbo mode and key binding for QTE prompts.",
            "Integrated GitHub Releases updater with one-click update check inside the Settings screen.",
          ],
        },
        {
          version: "v1.3.0",
          date: "2026-11-24",
          tag: "Automation",
          title: "VIP-Watchdog & crash session recovery",
          changes: [
            "Monitors disconnect codes (267 / 277 / 278 / 279 / 529) and RobloxPlayerBeta.exe process crashes.",
            "Direct private-server relaunch via roblox://placeId=...&linkCode=... URI with configurable map load delay.",
            "Automatically resumes Anti-AFK and the selected macro profile after reconnecting.",
          ],
        },
        {
          version: "v1.2.0",
          date: "2026-11-14",
          tag: "Input Engine",
          title: "Smooth Bezier, step table editor & EN/RU",
          changes: [
            "Smooth Bezier cursor interpolation with configurable micro-jitter and relative drag support.",
            "Macro step table editor with inline delay tuning, pruning, and human-readable .json profiles.",
            "Instant live UI switching between English and Russian (EN / RU).",
          ],
        },
        {
          version: "v1.0.0",
          date: "2026-11-02",
          tag: "Initial release",
          title: "Calm Obsidian UI, Anti-AFK & Mini-HUD",
          changes: [
            "Compact frameless 412×576 dark window with live Roblox process indicator and system tray minimization.",
            "Anti-AFK with 3 activity modes (Random, Ping-Pong, Zoom) and global hotkeys.",
            "Floating Mini-HUD overlay without stealing game focus and core autoclicker module.",
          ],
        },
      ],
    },
    footer: {
      tagline: `RobloxMacroSuite ${APP_VERSION} • Calm Obsidian`,
      disclaimer:
        "Independent external utility for Windows. Not affiliated with Roblox Corporation.",
      download: "Release history",
      github: "GitHub",
      backToTop: "Top ↑",
    },
  },
  ru: {
    meta: {
      title: `RobloxMacroSuite ${APP_VERSION} — Запись макросов Roblox для Windows`,
      description:
        "Записывайте и редактируйте макросы Roblox в Windows. Сохраняйте профили, задавайте условия по цвету или изображению и отслеживайте разрывы связи через Watchdog.",
    },
    skipLink: "Перейти к основному содержимому",
    nav: {
      ariaLabel: "Основная навигация",
      features: "Функции",
      requirements: "Требования",
      changelog: "Changelog",
    },
    header: {
      downloadShort: "Релизы",
      langToggleAria: "Переключить язык сайта",
    },
    hero: {
      badgeArch: "Windows 10 & 11 • External WinAPI",
      title: "Внешняя автоматизация Roblox без лишнего шума.",
      subtitleBefore: "Лёгкий десктопный комплекс в тёмном интерфейсе ",
      subtitleAccent: "Calm Obsidian",
      subtitleMiddle:
        ": умный Anti-AFK, запись макросов с кривыми Безье и относительными координатами, автокликер и VIP-Watchdog. Эмулирует ввод через ",
      subtitleCode: "SendInput",
      subtitleAfter: " без чтения памяти.",
      ctaDownload: "История релизов",
      ctaExplore: "Смотреть модули и интерфейс",
      footnote: "Portable сборка PyInstaller • Исходный код доступен на GitHub • EN / RU",
      telemetry: [
        { label: "ВВОД", value: "WinAPI SendInput" },
        { label: "КООРДИНАТЫ ОКНА", value: "0.0–1.0 (1080p / 2K / 4K)" },
        { label: "ПОИСК ШАБЛОНОВ", value: "numpy + Region Snipper" },
        { label: "ГЛОБАЛЬНЫЕ ХОТКЕИ", value: "F6 / F7 / F8 / F9 / F10" },
      ],
    },
    featuresSection: {
      eyebrow: "01 // МОДУЛИ АВТОМАТИЗАЦИИ",
      title: "Четыре экрана. Одно компактное окно.",
      subtitle:
        "Попробуйте интерактивный макет. Таймер, журнал и результаты проверки обновлений демонстрационные. Макет не управляет компьютером.",
      tablistAriaLabel: "Ключевые функции RobloxMacroSuite",
      windowTag: "412×576 FRAMELESS",
      uiThemeTag: "Calm Obsidian UI",
      prevScreenAria: "Предыдущий экран окна",
      nextScreenAria: "Следующий экран окна",
      features: [
        {
          id: "anti-afk",
          tabLabel: "Anti-AFK и Mini-HUD",
          hotkey: "F10",
          eyebrow: "20-МИНУТНЫЙ ТАЙМЕР АКТИВНОСТИ",
          title: "Умный Anti-AFK без лишних прыжков",
          summary:
            "Таймер до 20-минутного таймаута Roblox с пресетами 15–180 с, авто-фокусом окна, выбором клавиш и опциональным Mini-HUD поверх игры.",
          bullets: [
            "3 режима активности: Случайная, Ping-Pong и Зум",
            "Отправка скан-кодов клавиш только в активный процесс Roblox",
            "Живой счётчик сессии, пресеты (Прыжок / Фарм / Пинг) и строка LOG",
          ],
          metrics: [
            { label: "Лимит кика", value: "20:00" },
            { label: "Интервал", value: "45–150 с" },
            { label: "Хоткей", value: "F10" },
          ],
        },
        {
          id: "macro-bezier",
          tabLabel: "Макросы и Smooth Bezier",
          hotkey: "F6 / F7",
          eyebrow: "АДАПТИВНЫЕ ПРОФИЛИ 1080P — 4K",
          title: "Запись шагов и поиск по картинке",
          summary:
            "Относительные координаты клиентской области (0.0–1.0), плавные кривые Безье с джиттером ±15%, таблица шагов и Region Snipper для QTE.",
          bullets: [
            "Точная привязка GetClientRect + ClientToScreen для любого разрешения",
            "Шаг поиска шаблона (+ Img) на numpy с Турбо-режимом и привязкой клавиши",
            "Читаемые профили .json с base64-шаблонами и пакетным сдвигом пауз",
          ],
          metrics: [
            { label: "Координаты", value: "0.0–1.0" },
            { label: "Траектория", value: "Bezier + Jitter" },
            { label: "Запись / Старт", value: "F6 / F7" },
          ],
        },
        {
          id: "autoclicker-watchdog",
          tabLabel: "Утилиты и VIP-Watchdog",
          hotkey: "F9",
          eyebrow: "КЛИКИ И ПЕРЕПОДКЛЮЧЕНИЕ",
          title: "Автокликер и автореконнект при краше",
          summary:
            "Режимы Spam и Hold для ЛКМ/ПКМ с рандомизацией задержек, плюс мониторинг разрывов 267/277/278/279/529 и возврат на ваш VIP-сервер.",
          bullets: [
            "Интервал 45–85 мс с активацией Toggle или Hold-to-run и фильтром Roblox Only",
            "Автоматический перезапуск RobloxPlayerBeta.exe через roblox:// URI",
            "Возобновление Anti-AFK и выбранного макро-профиля после прогрузки",
          ],
          metrics: [
            { label: "Коды ошибок", value: "267 / 277 / 278 / 279 / 529" },
            { label: "Задержка клика", value: "45–85 мс" },
            { label: "Активация", value: "F9" },
          ],
        },
        {
          id: "settings-hotkeys",
          tabLabel: "Настройки, хоткеи и трей",
          hotkey: "F8",
          eyebrow: "ГИБКАЯ НАСТРОЙКА И ТРЕЙ",
          title: "Глобальные хоткеи, Mini-HUD и обновления",
          summary:
            "Переназначение F6, F7, F8 и F10, закрепление окна поверх всех, сворачивание в трей, переключение языка EN/RU и проверка релизов GitHub.",
          bullets: [
            "Переназначение хоткеев в один клик и быстрый сброс Reset",
            "Always on Top, сворачивание в трей и автозапуск Windows (HKCU)",
            "Встроенная проверка обновлений с GitHub Releases и папка DATA",
          ],
          metrics: [
            { label: "Языки", value: "EN / RU" },
            { label: "Стоп всего", value: "F8" },
            { label: "Версия", value: APP_VERSION },
          ],
        },
      ],
    },
    requirementsSection: {
      eyebrow: "02 // СИСТЕМНЫЕ ТРЕБОВАНИЯ И АРХИТЕКТУРА",
      title: "Windows 10 / 11 без лишних зависимостей",
      subtitleBefore: "Запускается из одного переносимого ",
      subtitleCode: "RobloxMacroSuite.exe",
      subtitleAfter: " или из исходников с Python 3.14.6.",
      envHeader: "Среда запуска",
      requirements: [
        {
          label: "Операционная система",
          value: "Windows 10 / 11 (64-bit)",
          detail: "Нативный ввод через стандартный Windows API (SendInput)",
        },
        {
          label: "Формат поставки",
          value: "Портативный .exe",
          detail: "Python входит в сборку. Установите Microsoft Visual C++ Redistributable (x64).",
        },
        {
          label: "Архитектура ввода",
          value: "WinAPI SendInput",
          detail: "Ноль DLL-инжектов, без чтения и модификации памяти клиента",
        },
        {
          label: "Запуск из исходников",
          value: "Python 3.14.6 • PySide6",
          detail: "Установите зависимости из requirements.txt и запустите main.py. EXE собирается через PyInstaller.",
        },
      ],
      hotkeysHeader: "Горячие клавиши",
      hotkeysNote: "F9 меняется в «Утилитах», остальные — в «Настройках»",
      hotkeys: [
        { key: "F9", action: "Переключить или удерживать автокликер" },
        { key: "F6", action: "Начать / остановить запись макроса" },
        { key: "F7", action: "Запустить активный макрос" },
        { key: "F8", action: "Остановить все активные задачи" },
        { key: "F10", action: "Запустить / остановить Anti-AFK" },
      ],
      privacy:
        "Глобальные перехватчики клавиатуры и мыши отслеживают горячие клавиши и записывают ввод. Воспроизведение имитирует ввод. Проверки экрана считывают пиксели, а снимки шаблонов могут сохраняться в профилях. Не публикуйте config.json и профили без проверки. Они хранятся рядом с EXE или в %APPDATA%\\RobloxMacroSuite, если папка недоступна для записи.",
      updates:
        "Ручная проверка обновлений обращается к GitHub Releases. Обновление загружается по HTTPS. Начиная с v1.4.6 требуется SHA-256, а установщик сохраняет резервную копию. Ограниченные локальные журналы исключают записанный ввод и содержимое профилей. Watchdog читает локальные журналы Roblox и может перезапустить клиент для повторного подключения.",
      rules: "Проверьте правила Roblox и конкретной игры. Игра без участия пользователя может привести к санкциям для аккаунта.",
      runtimeLink: "Установите Microsoft Visual C++ Redistributable (x64)",
      smartscreenTitle: "Перед запуском EXE",
      smartscreenBefore:
        "Обновите v1.4.4 вручную. После публикации v1.4.6 используйте ручное обновление и с v1.4.5. Скопируйте старый EXE и профили, затем сравните контрольную сумму релиза с результатом команды ",
      smartscreenAction: "Get-FileHash .\\RobloxMacroSuite.exe -Algorithm SHA256",
      smartscreenMid: ". Запускайте ",
      smartscreenAfter:
        " только при совпадении сумм и доверии к источнику. Хеш не подтверждает издателя.",
    },
    changelogSection: {
      eyebrow: "03 // ИСТОРИЯ РЕЛИЗОВ",
      title: "Changelog",
      expandAll: "Развернуть все",
      collapseAll: "Свернуть все",
      releases: [
        {
          version: APP_VERSION,
          date: "12.12.2026",
          tag: "Ручное обновление",
          title: "Системный Visual C++ Runtime",
          defaultOpen: true,
          changes: [
            "Установите Microsoft Visual C++ Redistributable (x64) перед заменой EXE версии v1.4.4.",
            "Добавлены уведомления о сторонних компонентах и комплект перекомпоновки LGPL.",
          ],
        },
        {
          version: "v1.4.4",
          date: "12.12.2026",
          tag: "Исправления",
          title: "Исправление перезапуска после обновления",
          changes: [
            "Обновлённый EXE распаковывается в собственный временный каталог PyInstaller.",
          ],
        },
        {
          version: "v1.4.3",
          date: "12.12.2026",
          tag: "Исправления",
          title: "Закрепление окна, сброс ввода и проверка обновлений",
          changes: [
            "Режим «Поверх всех окон» использует нативный порядок окон Windows, чтобы избежать моргания.",
            "При очистке плеер повторно отпускает клавиши и кнопки мыши после сбоя WinAPI.",
            "Обновления требуют HTTPS и проверяются по SHA-256 при наличии контрольной суммы.",
          ],
        },
        {
          version: "v1.4.2",
          date: "03.12.2026",
          tag: "Стабильность",
          title: "Стабильность, потокобезопасность и оптимизация WinAPI",
          changes: [
            "Исправлено падение при soft-reconnect клике Watchdog, переназначение хоткея Anti-AFK и залипание кнопки при переключении автокликера Hold → Toggle.",
            "Вызовы Watchdog переведены в основной поток Qt, общее состояние защищено _state_lock, а активный автокликер автоматически восстанавливается после реконнекта.",
            "Вызов EnumWindows вынесен из низкоуровневого хука мыши в кэш (~150 мс), проверка активности Roblox не снимает снапшот процессов ОС, а рекордер закрывает все незавершённые key_down / mouse_down.",
          ],
        },
        {
          version: "v1.4.1",
          date: "01.12.2026",
          tag: "Зрение и координаты",
          title: "Относительные координаты, Region Snipper и автообновление",
          changes: [
            "Относительные координаты клиентской области (0.0–1.0) через GetClientRect + ClientToScreen для переносимости профилей между 1080p, 2K и 4K.",
            "Встроенный инструмент выделения экрана (Region Snipper) и поиск шаблонов на numpy с Турбо-режимом и нажатием клавиши для QTE.",
            "Встроенный автообновлятор с GitHub Releases и установка новой версии в один клик из вкладки «Настройки».",
          ],
        },
        {
          version: "v1.3.0",
          date: "24.11.2026",
          tag: "Автоматизация",
          title: "VIP-Watchdog и восстановление сессии после краша",
          changes: [
            "Мониторинг разрывов соединения (267 / 277 / 278 / 279 / 529) и падений процесса RobloxPlayerBeta.exe.",
            "Прямой запуск приватного сервера по URI roblox://placeId=...&linkCode=... с ожиданием загрузки карты.",
            "Автоматический перезапуск Anti-AFK и макро-профиля после переподключения.",
          ],
        },
        {
          version: "v1.2.0",
          date: "14.11.2026",
          tag: "Движок ввода",
          title: "Smooth Bezier, табличный редактор шагов и EN/RU",
          changes: [
            "Плавное перемещение курсора по кривым Безье с настраиваемым микро-джиттером.",
            "Редактор шагов макроса с редактированием параметров и читаемыми .json-профилями.",
            "Мгновенное переключение интерфейса между английским и русским языками (EN / RU).",
          ],
        },
        {
          version: "v1.0.0",
          date: "02.11.2026",
          tag: "Первый публичный релиз",
          title: "Интерфейс Calm Obsidian, Anti-AFK и Mini-HUD",
          changes: [
            "Компактное тёмное окно 412×576 без системной рамки с живым индикатором статуса Roblox и сворачиванием в трей.",
            "Anti-AFK с 3 режимами активности (Случайная, Ping-Pong, Зум) и глобальными хоткеями.",
            "Плавающий Mini-HUD поверх окна игры без перехвата фокуса и базовый автокликер.",
          ],
        },
      ],
    },
    footer: {
      tagline: `RobloxMacroSuite ${APP_VERSION} • Calm Obsidian`,
      disclaimer:
        "Независимая внешняя утилита для Windows. Не связана с Roblox Corporation.",
      download: "История релизов",
      github: "GitHub",
      backToTop: "Наверх ↑",
    },
  },
};
