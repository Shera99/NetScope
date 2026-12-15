// Подписи маршрута для интерфейса: AS-цепочка, уровень, подстановка.
import type { LogicalObserved, Problem } from '../api/client';

/** AS-цепочка пути: «AS6939 → AS11170 → AS25152». */
export function asChain(route: LogicalObserved): string {
  return route.path.nodes.map((node) => `AS${String(node.asn)}`).join(' → ');
}

/** Уровень достоверности с заглавной буквы: High, Medium, Low, Speculative. */
export function levelLabel(level: LogicalObserved['final_level']): string {
  return level.charAt(0).toUpperCase() + level.slice(1);
}

/** Баннер подстановки или null, если путь наблюдался из самой A (S0, S1). */
export function substitutionBanner(route: LogicalObserved): string | null {
  const substitution = route.source_endpoint.substitution;
  if (!substitution?.banner) return null;
  if (substitution.banner === 'common_tail_only') {
    return 'Only the common tail of paths to B is shown; the path from A is not claimed.';
  }
  const vantage = substitution.vantage ? `AS${String(substitution.vantage.asn)}` : 'another network';
  return `Path shown from ${vantage}, not from A.`;
}

/** Сообщение об ошибке API для пользователя: по коду, без detail сервера (09 §10.3). */
export function problemMessage(problem: Problem): string {
  switch (problem.code) {
    case 'ENDPOINT_AMBIGUOUS':
      return 'This prefix is announced by several networks. Choose one:';
    case 'ENDPOINT_NEEDS_NETWORK_CHOICE':
      return 'A place is not a network. Enter an AS number, an IP address or a prefix.';
    case 'DATA_REBUILDING':
      return 'Routing data is being rebuilt. Try again in a few seconds.';
    case 'VALIDATION_ERROR':
      return 'Check the input: ' + (problem.errors ?? []).map((e) => e.pointer).join(', ');
    default:
      return problem.title;
  }
}

/** Город для подписи: без района в скобках («Moscow (Tsentralnyy …)» → «Moscow»), со страной. */
export function cityLabel(city: string | null | undefined, country: string | null | undefined): string {
  const name = (city ?? '').replace(/\s*\(.*\)\s*$/, '').trim();
  return [name, country].filter(Boolean).join(', ') || 'Unknown place';
}

/** Короткое имя AS: «COGENT-174 - Cogent Communications, LLC» → «Cogent Communications». */
export function shortAsName(name: string | null | undefined): string {
  if (!name) return '';
  const dash = name.indexOf(' - ');
  let short = dash >= 0 ? name.slice(dash + 3) : name.split(' ').slice(1).join(' ') || name;
  short = short.replace(/,?\s+(LLC|Inc\.?|Ltd\.?|L\.L\.C\.|PJSC|JSC|S\.p\.A\.|GmbH|B\.V\.)$/i, '').trim();
  return short.length > 28 ? `${short.slice(0, 27)}…` : short;
}
