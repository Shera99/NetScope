// Каталоги строк интерфейса (09 §4.5): исходный язык — английский, RU — по решению владельца.
// Извлечение: pnpm i18n:extract; компиляция .po — на лету плагином @lingui/vite-plugin.
import { defineConfig } from '@lingui/cli';

export default defineConfig({
  sourceLocale: 'en',
  locales: ['en', 'ru'],
  fallbackLocales: { default: 'en' },
  catalogs: [{ path: '<rootDir>/src/locales/{locale}/messages', include: ['src'] }],
});
