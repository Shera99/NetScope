// Облегчает подложку Natural Earth: убирает атрибуты стран (карте нужен только контур)
// и округляет координаты до 0,001° (~100 м). 3 МБ → ~1,7 МБ.
// Запуск: node scripts/slim-basemap.mjs <вход.geojson> <выход.geojson>
import { readFileSync, writeFileSync } from 'node:fs';

const [input, output] = process.argv.slice(2);
if (!input || !output) throw new Error('usage: slim-basemap.mjs <in> <out>');

const round = (c) => (typeof c[0] === 'number' ? [Math.round(c[0] * 1000) / 1000, Math.round(c[1] * 1000) / 1000] : c.map(round));
const source = JSON.parse(readFileSync(input, 'utf8'));
const slim = {
  type: 'FeatureCollection',
  features: source.features.map((f) => ({
    type: 'Feature',
    properties: { iso: f.properties.ISO_A2_EH ?? f.properties.ISO_A2 ?? null },
    geometry: { type: f.geometry.type, coordinates: round(f.geometry.coordinates) },
  })),
};
writeFileSync(output, JSON.stringify(slim));
console.log(`${output}: ${String(slim.features.length)} стран`);
