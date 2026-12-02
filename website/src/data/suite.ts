export const RELEASES_URL =
  "https://github.com/LolGOL/RobloxMacroSuite/releases/latest";
export const REPO_URL = "https://github.com/LolGOL/RobloxMacroSuite";
export const APP_VERSION = "v1.4.1";

export type FeatureId = "anti-afk" | "macro-bezier" | "autoclicker-watchdog";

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

export const FEATURES: readonly FeatureSpec[] = [
  {
    id: "anti-afk",
    tabLabel: "Anti-AFK и Mini-HUD",
    hotkey: "F10",
    eyebrow: "ЗАЩИТА ОТ 20-МИНУТНОГО КИКА",
    title: "Умный Anti-AFK без лишних прыжков",
    summary:
      "Таймер до 20-минутного таймаута Roblox с рандомизированными интервалами 60–180 с, автофокусом окна и опциональным Mini-HUD поверх игры.",
    bullets: [
      "3 режима активности: Случайный, Ping-Pong и Safe Zoom",
      "Отправка скан-кодов клавиш только в активный процесс Roblox",
      "Компактный плавающий Mini-HUD без перехвата фокуса окна",
    ],
    metrics: [
      { label: "Лимит кика", value: "20:00" },
      { label: "Интервал", value: "60–180 с" },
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
      "Относительные координаты клиентской области (0.0–1.0), плавные кривые Безье с микро-джиттером и встроенный Region Snipper для QTE и меню.",
    bullets: [
      "Точная привязка GetClientRect + ClientToScreen для любого разрешения",
      "Шаг «Найти и кликнуть картинку» с Турбо-режимом и привязкой клавиши",
      "Читаемые профили .json с шаблонами изображений в base64",
    ],
    metrics: [
      { label: "Координаты", value: "0.0–1.0" },
      { label: "Траектория", value: "Bezier + Jitter" },
      { label: "Запись / Старт", value: "F6 / F7" },
    ],
  },
  {
    id: "autoclicker-watchdog",
    tabLabel: "Автокликер и VIP-Watchdog",
    hotkey: "F9",
    eyebrow: "АВТОНОМНЫЙ ФАРМ 24/7",
    title: "Гибкий кликер и автореконнект при краше",
    summary:
      "Режимы Spam и Hold для ЛКМ/ПКМ/клавиш с рандомизацией задержек, плюс мониторинг разрывов 267/277/278/279/529 и возврат на ваш VIP-сервер.",
    bullets: [
      "Интервал 45–85 мс с джиттером и активацией Toggle или Hold",
      "Автоматический перезапуск RobloxPlayerBeta.exe через roblox:// URI",
      "Возобновление Anti-AFK и выбранного макро-профиля после прогрузки",
    ],
    metrics: [
      { label: "Коды ошибок", value: "267 / 277 / 279 / 529" },
      { label: "Задержка клика", value: "45–85 мс" },
      { label: "Активация", value: "F9" },
    ],
  },
];

export interface HotkeyItem {
  key: string;
  action: string;
}

export const GLOBAL_HOTKEYS: readonly HotkeyItem[] = [
  { key: "F6", action: "Начать / остановить запись макроса" },
  { key: "F7", action: "Запустить / поставить на паузу макрос" },
  { key: "F8", action: "Остановить все активные задачи" },
  { key: "F9", action: "Переключить или удерживать автокликер" },
  { key: "F10", action: "Запустить / остановить Anti-AFK" },
];

export interface RequirementRow {
  label: string;
  value: string;
  detail: string;
}

export const SYSTEM_REQUIREMENTS: readonly RequirementRow[] = [
  {
    label: "Операционная система",
    value: "Windows 10 / 11 (64-bit)",
    detail: "Нативный ввод через стандартный Windows API (SendInput)",
  },
  {
    label: "Формат поставки",
    value: "Portable .exe (~28 МБ)",
    detail: "Без установщика — config.json и профили хранятся рядом с файлом",
  },
  {
    label: "Архитектура ввода",
    value: "100% External WinAPI",
    detail: "Ноль DLL-инжектов, без чтения и модификации памяти клиента",
  },
  {
    label: "Запуск из исходников",
    value: "Python 3.11+ • PySide6",
    detail: "Открытый код: pynput, mss, numpy и PyInstaller для сборки",
  },
];

export interface ChangelogRelease {
  version: string;
  date: string;
  tag: string;
  title: string;
  defaultOpen?: boolean;
  changes: readonly string[];
}

export const CHANGELOG_RELEASES: readonly ChangelogRelease[] = [
  {
    version: "v1.4.1",
    date: "01.12.2026",
    tag: "Актуальный релиз",
    title: "Относительные координаты, Region Snipper и автообновление",
    defaultOpen: true,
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
    title: "Smooth Bezier, табличный редактор шагов и RU/EN",
    changes: [
      "Плавное перемещение курсора по кривым Безье с настраиваемым микро-джиттером.",
      "Редактор шагов макроса с редактированием параметров по двойному клику и читаемыми .json-профилями.",
      "Мгновенное переключение интерфейса между русским и английским языками (RU / EN).",
    ],
  },
  {
    version: "v1.0.0",
    date: "02.11.2026",
    tag: "Первый публичный релиз",
    title: "Интерфейс Calm Obsidian, Anti-AFK и Mini-HUD",
    changes: [
      "Компактное тёмное окно 412×576 без системной рамки с живым индикатором статуса Roblox и сворачиванием в трей.",
      "Anti-AFK с 3 режимами активности (Случайный, Ping-Pong, Safe Zoom) и глобальными хоткеями F6–F10.",
      "Плавающий Mini-HUD поверх окна игры без перехвата фокуса и базовый автокликер.",
    ],
  },
];
