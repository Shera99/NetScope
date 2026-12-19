// Повтор запроса, когда сервер занят (слой L1, 07 §7.1): 503 SERVICE_UNAVAILABLE с коротким
// Retry-After. Экран сравнения сам запрашивает сравнение и каждый маршрут набора сразу и может
// занять весь потолок расчётов — без повтора часть маршрутов осталась бы незагруженной.
import { ProblemError } from './client';

const MAX_RETRIES = 3;
/** Дольше пользователь не ждёт: показывается ошибка. */
const MAX_WAIT_S = 5;

function waitSeconds(error: unknown): number | null {
  if (!(error instanceof ProblemError) || error.problem.code !== 'SERVICE_UNAVAILABLE') return null;
  const wait = error.problem.retry_after;
  return wait != null && wait <= MAX_WAIT_S ? wait : null;
}

export function shouldRetry(failureCount: number, error: unknown): boolean {
  return failureCount < MAX_RETRIES && waitSeconds(error) !== null;
}

/** Пауза из Retry-After с разбросом до 50 %: отказанные вместе запросы не приходят вместе снова. */
export function retryDelay(_attempt: number, error: unknown): number {
  return (waitSeconds(error) ?? 1) * 1000 * (1 + Math.random() / 2);
}
