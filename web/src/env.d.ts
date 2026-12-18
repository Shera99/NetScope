// Переменные сборки Vite (import.meta.env), которые читает SPA.
interface ImportMetaEnv {
  /** Origin раздачи тайлов в проде (например https://tiles.example.org); локально не задаётся. */
  readonly VITE_TILES_ORIGIN?: string;
  /** Оператор сайта (имя и страна) для политики приватности; в проде обязателен. */
  readonly VITE_OPERATOR_NAME?: string;
  /** Публичный адрес для вопросов о данных; в проде обязателен. */
  readonly VITE_PRIVACY_EMAIL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
