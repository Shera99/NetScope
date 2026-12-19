// Точка входа SPA: шрифты (свои, без запросов к сторонним CDN), токены, провайдер TanStack Query.
import '@fontsource-variable/inter';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/500.css';
import '@fontsource/space-grotesk/600.css';
import './app/tokens.css';

import { I18nProvider } from '@lingui/react';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from '@tanstack/react-router';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { retryDelay, shouldRetry } from './api/retry';
import { router } from './app/router';
import { activate, i18n, initialLocale } from './i18n/i18n';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: shouldRetry, retryDelay, refetchOnWindowFocus: false } },
});

const root = document.getElementById('root');
if (!root) throw new Error('Нет элемента #root');

// Первый кадр — сразу на выбранном языке. Каталог не загрузился — интерфейс остаётся английским.
// Без await на верхнем уровне: чанк каталога может зависеть от этого модуля.
void activate(initialLocale())
  .catch(() => undefined)
  .then(() => {
    createRoot(root).render(
      <StrictMode>
        <I18nProvider i18n={i18n}>
          <QueryClientProvider client={queryClient}>
            <RouterProvider router={router} />
          </QueryClientProvider>
        </I18nProvider>
      </StrictMode>,
    );
  });
