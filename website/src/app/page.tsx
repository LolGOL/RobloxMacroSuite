import { ChangelogSection } from "@/components/ChangelogSection";
import { FeatureShowcase } from "@/components/FeatureShowcase";
import {
  ArrowUpRightIcon,
  DownloadIcon,
  ShieldCheckIcon,
  TerminalWindowIcon,
} from "@/components/Icons";
import {
  APP_VERSION,
  GLOBAL_HOTKEYS,
  RELEASES_URL,
  REPO_URL,
  SYSTEM_REQUIREMENTS,
} from "@/data/suite";

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col bg-sunken text-ink-primary">
      <a href="#main-content" className="skip-link">
        Перейти к основному содержимому
      </a>

      {/* Header */}
      <header className="border-b border-[var(--border-subtle)] bg-sunken">
        <div className="mx-auto flex h-14 w-full max-w-[1160px] items-center justify-between gap-4 px-4 sm:px-6">
          <a
            href="#top"
            className="inline-flex items-center gap-2.5 rounded-[var(--radius-control)] py-1 text-sm font-medium text-ink-primary"
          >
            <span
              className="flex size-6 items-center justify-center rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-elevated font-mono text-xs font-semibold text-ink-primary"
              aria-hidden="true"
            >
              R
            </span>
            <span className="font-display text-sm font-medium tracking-[-0.02em]">
              RobloxMacroSuite
            </span>
          </a>

          <nav aria-label="Основная навигация" className="hidden items-center gap-6 md:flex">
            <a
              href="#features"
              className="text-xs font-medium text-ink-secondary transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              Функции
            </a>
            <a
              href="#requirements"
              className="text-xs font-medium text-ink-secondary transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              Требования
            </a>
            <a
              href="#changelog"
              className="text-xs font-medium text-ink-secondary transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              Changelog
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-9 items-center gap-1.5 rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-canvas px-3 py-1.5 font-mono text-xs text-ink-secondary transition-[border-color,color,background-color] duration-[110ms] ease-[var(--ease-snap)] hover:border-[var(--border-strong)] hover:bg-elevated hover:text-ink-primary"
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
              <span>.exe {APP_VERSION}</span>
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
                <span className="text-ink-secondary">
                  Windows 10 &amp; 11 • External WinAPI
                </span>
              </div>

              <h1 className="mt-6 font-display text-3xl font-medium leading-[1.08] tracking-[-0.03em] text-ink-primary sm:text-5xl lg:text-[54px]">
                Внешняя автоматизация Roblox без лишнего шума.
              </h1>

              <p className="mt-5 max-w-2xl text-base leading-relaxed text-ink-secondary sm:text-lg">
                Лёгкий десктопный комплекс в тёмном интерфейсе{" "}
                <span className="text-ink-primary">Calm Obsidian</span>: умный
                Anti-AFK, запись макросов с кривыми Безье и относительными
                координатами, автокликер и VIP-Watchdog. Работает только через{" "}
                <code className="rounded-[var(--radius-control)] border border-[var(--border-subtle)] bg-elevated px-1.5 py-0.5 font-mono text-[0.88em] text-ink-primary">
                  SendInput
                </code>{" "}
                без чтения памяти.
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
                  <span>Скачать для Windows (.exe)</span>
                </a>

                <a
                  href="#features"
                  className="inline-flex min-h-12 items-center justify-center gap-2 rounded-[var(--radius-control)] border border-[var(--border-strong)] bg-canvas px-5 py-3 text-sm font-medium text-ink-primary transition-[background-color,border-color] duration-[110ms] ease-[var(--ease-snap)] hover:border-[var(--border-active)] hover:bg-elevated"
                >
                  <TerminalWindowIcon className="size-4 text-ink-secondary" />
                  <span>Смотреть модули и интерфейс</span>
                </a>
              </div>

              <p className="mt-3 font-mono text-xs tabular-nums text-ink-muted">
                Portable сборка PyInstaller • Исходный код открыт на GitHub • RU / EN
              </p>
            </div>

            {/* 4-cell Hardware Telemetry Strip */}
            <dl className="mt-14 grid grid-cols-1 divide-y divide-[var(--border-subtle)] overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
              <div className="p-4 sm:border-b sm:border-[var(--border-subtle)] lg:border-b-0">
                <dt className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-muted">
                  БЕЗОПАСНОСТЬ
                </dt>
                <dd className="mt-1.5 font-mono text-sm font-medium tabular-nums text-ink-primary">
                  0 DLL / 0 Memory Read
                </dd>
              </div>
              <div className="p-4 sm:border-b sm:border-[var(--border-subtle)] lg:border-b-0">
                <dt className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-muted">
                  КООРДИНАТЫ ОКНА
                </dt>
                <dd className="mt-1.5 font-mono text-sm font-medium tabular-nums text-ink-primary">
                  0.0–1.0 (1080p / 2K / 4K)
                </dd>
              </div>
              <div className="p-4">
                <dt className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-muted">
                  ПОИСК ШАБЛОНОВ
                </dt>
                <dd className="mt-1.5 font-mono text-sm font-medium tabular-nums text-ink-primary">
                  numpy + Region Snipper
                </dd>
              </div>
              <div className="p-4">
                <dt className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-muted">
                  ГЛОБАЛЬНЫЕ ХОТКЕИ
                </dt>
                <dd className="mt-1.5 font-mono text-sm font-medium tabular-nums text-ink-primary">
                  F6 / F7 / F8 / F9 / F10
                </dd>
              </div>
            </dl>
          </div>
        </section>

        {/* Interactive Feature Tabs + App Window Mockup */}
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
                02 // СИСТЕМНЫЕ ТРЕБОВАНИЯ И АРХИТЕКТУРА
              </p>
              <h2
                id="requirements-heading"
                className="mt-2 font-display text-2xl font-medium tracking-[-0.025em] text-ink-primary sm:text-3xl"
              >
                Windows 10 / 11 без лишних зависимостей
              </h2>
            </div>
            <p className="max-w-md text-sm leading-relaxed text-ink-secondary">
              Запускается из одного переносимого{" "}
              <code className="font-mono text-xs text-ink-primary">
                RobloxMacroSuite.exe
              </code>{" "}
              или напрямую из Python 3.11+ исходников.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Specs Matrix */}
            <div className="overflow-hidden rounded-[var(--radius-section)] border border-[var(--border-subtle)] bg-canvas lg:col-span-7">
              <div className="border-b border-[var(--border-subtle)] bg-elevated/60 px-5 py-3">
                <h3 className="font-mono text-xs uppercase tracking-[0.08em] text-ink-secondary">
                  Среда запуска
                </h3>
              </div>
              <dl className="divide-y divide-[var(--border-subtle)]">
                {SYSTEM_REQUIREMENTS.map((row) => (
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
                    Горячие клавиши
                  </h3>
                  <span className="font-mono text-[10px] text-ink-muted">
                    Настраиваются в UI
                  </span>
                </div>
                <ul className="divide-y divide-[var(--border-subtle)]">
                  {GLOBAL_HOTKEYS.map((item) => (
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
                    SmartScreen и UIPI на Windows
                  </h3>
                </div>
                <p className="mt-2.5 text-xs leading-relaxed text-ink-secondary">
                  Так как это бесплатная open-source сборка без платного
                  EV-сертификата, при первом запуске Windows SmartScreen может
                  показать запрос: выберите{" "}
                  <span className="text-ink-primary">
                    «Подробнее» → «Выполнить в любом случае»
                  </span>{" "}
                  или соберите{" "}
                  <code className="font-mono text-ink-primary">.exe</code> из
                  исходников через <code className="font-mono text-ink-primary">build.bat</code>.
                  При блокировке ввода политикой UIPI запустите утилиту от имени
                  администратора.
                </p>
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
              RobloxMacroSuite {APP_VERSION} • Calm Obsidian
            </span>
            <span>
              Независимая внешняя утилита для Windows. Не связана с Roblox
              Corporation.
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-5 font-mono">
            <a
              href={RELEASES_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              Скачать (.exe)
            </a>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              GitHub
            </a>
            <a
              href="#top"
              className="transition-[color] duration-[110ms] ease-[var(--ease-snap)] hover:text-ink-primary"
            >
              Наверх ↑
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
