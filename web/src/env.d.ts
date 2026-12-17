// Переменные сборки Vite (import.meta.env), которые читает SPA.
interface ImportMetaEnv {
  /** Origin раздачи тайлов в проде (например https://tiles.example.org); локально не задаётся. */
  readonly VITE_TILES_ORIGIN?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
