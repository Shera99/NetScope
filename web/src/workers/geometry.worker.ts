// Web Worker геометрии (09 §8): дуги считаются вне главного потока.
import { bowedArc, type LngLat } from '../routes/geometry';

export interface ArcRequest {
  id: number;
  a: LngLat;
  b: LngLat;
}

export interface ArcResponse {
  id: number;
  arc: LngLat[];
}

self.onmessage = (event: MessageEvent<ArcRequest>) => {
  const { id, a, b } = event.data;
  const response: ArcResponse = { id, arc: bowedArc(a, b) };
  self.postMessage(response);
};
