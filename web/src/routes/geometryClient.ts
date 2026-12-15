// Клиент Web Worker геометрии: промис на каждый запрос дуги.
import type { ArcRequest, ArcResponse } from '../workers/geometry.worker';
import type { LngLat } from './geometry';

let worker: Worker | null = null;
let nextId = 1;
const pending = new Map<number, (arc: LngLat[]) => void>();

function getWorker(): Worker {
  if (!worker) {
    worker = new Worker(new URL('../workers/geometry.worker.ts', import.meta.url), { type: 'module' });
    worker.onmessage = (event: MessageEvent<ArcResponse>) => {
      const resolve = pending.get(event.data.id);
      pending.delete(event.data.id);
      resolve?.(event.data.arc);
    };
  }
  return worker;
}

/** Дуга логического пути A→B, посчитанная в воркере. */
export function computeArc(a: LngLat, b: LngLat): Promise<LngLat[]> {
  const id = nextId++;
  return new Promise((resolve) => {
    pending.set(id, resolve);
    const request: ArcRequest = { id, a, b };
    getWorker().postMessage(request);
  });
}
