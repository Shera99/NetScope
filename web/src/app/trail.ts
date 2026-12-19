// Пройденные экраны по записям истории браузера: по ним «назад» и закрытие карточки находят,
// на сколько записей вернуться. Возврат не добавляет новых записей, иначе карточка и маршрут
// ссылались бы друг на друга по кругу. Живёт в памяти вкладки: после перезагрузки страницы
// прежние экраны неизвестны, и возврат идёт на одну запись.

/** Экран — путь и точки маршрута. Настройки вида (проекция, слои, набор сравнения) не в счёт. */
export function screenKey(pathname: string, search: { a?: string; b?: string; r?: string }): string {
  return [pathname, search.a ?? '', search.b ?? '', search.r ?? ''].join('|');
}

export class Trail {
  private readonly keys = new Map<number, string>();

  record(index: number, key: string): void {
    this.keys.set(index, key);
  }

  /** Смещение до ближайшей прошлой записи с экраном key; null — такой не было. */
  offsetTo(key: string, current: number): number | null {
    for (let i = current - 1; i >= 0; i--) if (this.keys.get(i) === key) return i - current;
    return null;
  }

  /** Смещение до прошлого экрана, отличного от key; null — раньше был только он или ничего. */
  offsetToPrevious(key: string, current: number): number | null {
    for (let i = current - 1; i >= 0; i--) if (this.keys.get(i) !== key) return i - current;
    return null;
  }
}
