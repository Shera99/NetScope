// Типизированный клиент API /v1: типы генерируются из OpenAPI (`make web-types`),
// ручных DTO нет (09 §3.2).
import createClient from 'openapi-fetch';

import type { components, paths } from './schema';

export type Schemas = components['schemas'];
export type RouteSet = Schemas['RouteSet'];
export type RouteSetItem = Schemas['RouteSetItem'];
export type LogicalObserved = Schemas['LogicalObserved'];
export type Problem = Schemas['Problem'];
export type Meta = Schemas['Meta'];

// Один origin с API: в dev запросы /v1 проксирует Vite, в проде — тот же домен.
export const api = createClient<paths>({ baseUrl: '' });

/** Ошибка API в формате RFC 9457: несёт тело Problem. */
export class ProblemError extends Error {
  readonly problem: Problem;

  constructor(problem: Problem) {
    super(problem.title);
    this.name = 'ProblemError';
    this.problem = problem;
  }
}

function isProblem(value: unknown): value is Problem {
  return typeof value === 'object' && value !== null && 'code' in value && 'status' in value;
}

/** Ошибка по ответу без данных: тело Problem, если оно есть, иначе по статусу HTTP. */
export function toProblemError(error: unknown, response: Response): ProblemError {
  if (isProblem(error)) return new ProblemError(error);
  return new ProblemError({
    type: 'about:blank',
    title: response.statusText || 'Request failed',
    status: response.status,
    code: response.status >= 500 ? 'SERVICE_UNAVAILABLE' : 'BAD_REQUEST',
    request_id: response.headers.get('X-Request-ID') ?? '',
  });
}
