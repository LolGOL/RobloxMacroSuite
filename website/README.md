# RobloxMacroSuite — Landing Website

Минималистичный лендинг для десктопной утилиты **RobloxMacroSuite** на базе Next.js (App Router), TypeScript и Tailwind CSS v4.

## Локальный запуск

```bash
cd website
npm install
npm run dev
```

Проверка production-сборки:

```bash
npm run lint
npm run build
npm run start
```

## Деплой на Vercel

Проект находится в подпапке `website/`, чтобы не смешивать фронтенд с файлами основного приложения:

1. Импортируйте репозиторий в Vercel.
2. В настройках проекта укажите **Root Directory**: `website`.
3. Фреймворк определится автоматически как **Next.js** (дополнительно зафиксировано в `vercel.json`).
4. Нажмите **Deploy**.
