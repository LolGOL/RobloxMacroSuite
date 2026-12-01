[🇺🇸 English](README.md) | [🇷🇺 Русский](README.ru.md)

<div align="center">

# Roblox Macro Suite

**Лёгкий внешний комплекс для автоматизации Roblox (Roblox Macro, Anti-AFK, Auto-Reconnect, Bezier Mouse) в тёмном интерфейсе *Calm Obsidian* — современная альтернатива TinyTask для Windows.**

[![Latest Release](https://img.shields.io/github/v/release/LolGOL/RobloxMacroSuite?style=for-the-badge&color=22c55e&label=%D0%A0%D0%B5%D0%BB%D0%B8%D0%B7)](https://github.com/LolGOL/RobloxMacroSuite/releases/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078d4?style=for-the-badge&logo=windows)](https://github.com/LolGOL/RobloxMacroSuite/releases/latest)
[![Tech Stack](https://img.shields.io/badge/Stack-Python%203.11%2B%20%E2%80%A2%20PySide6%20%E2%80%A2%20WinAPI-3776ab?style=for-the-badge&logo=python&logoColor=white)](#%D0%B7%D0%B0%D0%BF%D1%83%D1%81%D0%BA-%D0%B8%D0%B7-%D0%B8%D1%81%D1%85%D0%BE%D0%B4%D0%BD%D0%B8%D0%BA%D0%BE%D0%B2)
[![Downloads](https://img.shields.io/github/downloads/LolGOL/RobloxMacroSuite/total?style=for-the-badge&color=8b5cf6&label=%D0%A1%D0%BA%D0%B0%D1%87%D0%B8%D0%B2%D0%B0%D0%BD%D0%B8%D0%B9)](https://github.com/LolGOL/RobloxMacroSuite/releases)

</div>

---

## Обзор интерфейса

Утилита построена на компактном тёмном интерфейсе **Calm Obsidian** (`PySide6`) без лишнего визуального шума, с живыми индикаторами состояния Roblox и опциональным мини-виджетом поверх окна игры.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/afk_tab.png" alt="Вкладка Anti-AFK" width="360"/><br/>
      <sub><b>Anti-AFK</b> — таймер до 20-минутного кика, пресеты и 3 режима активности</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/macro_tab.png" alt="Вкладка Макросы с Smooth Mouse" width="360"/><br/>
      <sub><b>Макросы</b> — табличный редактор шагов, относительная камера и Smooth Bezier</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/utilities_tab.png" alt="Вкладка Утилиты: Автокликер и Watchdog" width="360"/><br/>
      <sub><b>Утилиты</b> — гибкий автокликер и авто-реконнект Watchdog</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/mini_hud.png" alt="Плавающий Mini-HUD поверх игры" width="360"/><br/>
      <sub><b>Mini-HUD</b> — компактный оверлей статуса поверх окна игры без перехвата фокуса</sub>
    </td>
  </tr>
</table>

---

## Безопасность от банов (100% External & Safe)

> [!IMPORTANT]
> **Безопасно по архитектуре:** `Roblox Macro Suite` работает **исключительно через стандартный Windows API (`SendInput`)** с аппаратными scan-кодами клавиш.
> - Программа **не читает и не изменяет память процесса** Roblox.
> - **Без DLL-инжектов**, драйверов ядра и вмешательства в файлы клиента.
> - **Полностью открытый исходный код** — каждый системный вызов, формулу траектории и логику Watchdog можно проверить прямо в репозитории.

---

## ✨ Основные возможности

* **Относительные координаты окна (`0.0–1.0`):** записывает действия мыши и проверку пикселей относительно внутренней клиентской области окна Roblox (`GetClientRect` + `ClientToScreen`), не сбиваясь из-за рамки заголовка Windows. Один `.json`-профиль одинаково точно работает на мониторах `1080p`, `2K`, `4K` и в оконном режиме (сохранена полная совместимость со старыми профилями).
* **Ножницы экрана и поиск по картинке:** встроенный инструмент выделения фрагмента экрана (`Region Snipper`) и лёгкий движок поиска шаблонов на базе `numpy` (без тяжёлого OpenCV). Шаги **«Найти и кликнуть картинку»** (`click_image`) и **«Ждать картинку»** (`wait_image`) позволяют нажимать динамические кнопки, проходить мини-игры и реагировать на заполнение инвентаря. Шаблоны хранятся в `base64` прямо внутри `.json`-файла профиля.
* **VIP-Watchdog и автозапуск при краше:** отслеживает ошибки разрыва соединения (`267 / 277 / 278 / 279 / 529`) и закрытие клиента `RobloxPlayerBeta.exe`. Автоматически перезапускает игру напрямую на ваш приватный VIP-сервер (`roblox://placeId=...&linkCode=...`), выжидает прогрузку карты и сам возобновляет работу макроса и Anti-AFK.
* **Плавные кривые Безье:** естественные траектории движения курсора с микро-дрожанием вместо резких телепортов мыши.
* **Визуальный редактор шагов и Mini-HUD:** удобная таблица шагов с быстрой кнопкой `+ Карт.`, редактированием по двойному клику и компактным оверлеем поверх игры.
* **Двуязычный интерфейс (`RU / EN`):** мгновенное переключение между русским и английским языками на лету.

## 🆚 Сравнение с TinyTask

| Функция | TinyTask | Roblox Macro Suite `v1.4.0` |
| :--- | :---: | :---: |
| **Относительные координаты окна** | ❌ Жёсткие пиксели экрана | ✅ Адаптация под любое разрешение |
| **Поиск и клик по картинке** | ❌ | ✅ Встроенные ножницы + шаблоны в `.json` |
| **VIP-реконнект и перезапуск при краше** | ❌ | ✅ Запуск через `roblox://` + авто-продолжение |
| **Плавное движение мыши (Безье)** | ❌ Резкие рывки | ✅ Естественные дуги и микро-джиттер |
| **Редактор шагов и читаемые профили** | ❌ Закрытый формат `.rec` | ✅ Открытый редактируемый `.json` |
| **Встроенный Anti-AFK и Mini-HUD** | ❌ | ✅ Есть из коробки |
| **Внедрение в память игры** | ✅ Внешний | ✅ 100% внешний WinAPI (`SendInput`) |

---

## Быстрый старт

### Вариант 1: Скачать готовый `.exe` (рекомендуется)

1. Перейдите на страницу [**Последнего релиза (Releases)**](https://github.com/LolGOL/RobloxMacroSuite/releases/latest).
2. Скачайте файл **`RobloxMacroSuite.exe`** из блока **Assets**.
3. Запустите `RobloxMacroSuite.exe` — установка не требуется (профили и `config.json` сохраняются рядом с программой).

> [!NOTE]
> **Предупреждение Windows SmartScreen:** поскольку это бесплатная open-source сборка без платной цифровой подписи (EV-сертификата), при первом запуске Windows SmartScreen может показать предупреждение *«Система Windows защитила ваш компьютер»*. Нажмите **Подробнее** → **Выполнить в любом случае** или соберите `.exe` самостоятельно из исходников ниже.
>
> Если игра не реагирует на ввод из-за политики изоляции прав Windows (**UIPI**), запустите `RobloxMacroSuite.exe` **от имени администратора**.

---

### Глобальные горячие клавиши

Все горячие клавиши можно переназначить во вкладке **Настройки**:

| Клавиша по умолчанию | Действие |
| :---: | :--- |
| **`F6`** | Начать / остановить запись макроса |
| **`F7`** | Запустить / поставить на паузу воспроизведение макроса |
| **`F8`** | Остановить все активные задачи (макрос, Anti-AFK, автокликер) |
| **`F9`** | Включить / выключить (или удерживать) автокликер |
| **`F10`** | Запустить / остановить Anti-AFK |

---

## Запуск из исходников

Требуется **Windows 10 / 11** и **Python 3.11+**:

```powershell
git clone https://github.com/LolGOL/RobloxMacroSuite.git
cd RobloxMacroSuite

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python main.py
```

### Тесты и сборка `.exe`

```powershell
# Запуск unit и smoke-тестов
python -m unittest discover -s tests -v

# Сборка автономного dist\RobloxMacroSuite.exe через PyInstaller
.\build.bat
```
