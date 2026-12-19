// Поле точки A или B с подсказками поиска — combobox по образцу APG (09 §3.1, §13):
// стрелки выбирают подсказку, Enter подставляет, Escape закрывает список; «×» очищает поле
// и сбрасывает точку в маршруте (onClear).
import { useLingui } from '@lingui/react/macro';
import { useId, useRef, useState, type KeyboardEvent } from 'react';

import styles from './SearchBar.module.css';
import { useSearch, type SearchResult } from './useSearch';

interface Props {
  tag: 'A' | 'B';
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  label: string;
  /** Во что разрешена точка по ответу API, когда поле не меняли. */
  hint: string | null;
  /** «×»: точка убирается и из маршрута — карта и панель возвращаются к началу. */
  onClear: () => void;
  /** Выбран город: это не сеть — поле не меняется, карта перемещается к городу. */
  onPlace: (result: SearchResult) => void;
  /** Выбран подводный кабель: открывается его карточка, точка остаётся прежней. */
  onCable: (cableId: string) => void;
}

/** Что подставить в поле: номер AS как «AS6939», IP и префикс как есть. */
export function valueOf(result: SearchResult): string {
  return result.type === 'asn' ? `AS${result.id}` : result.id;
}

export function EndpointField({ tag, value, onChange, placeholder, label, hint, onClear, onPlace, onCable }: Props) {
  const { t } = useLingui();
  const listId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const search = useSearch(value, open);
  const results = open ? (search.data ?? []) : [];

  const pick = (result: SearchResult) => {
    if (result.type === 'city') onPlace(result);
    else if (result.type === 'cable') onCable(result.id);
    else onChange(valueOf(result));
    setOpen(false);
    setActive(-1);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown' && results.length > 0) {
      event.preventDefault();
      setOpen(true);
      setActive((i) => (i + 1) % results.length);
    } else if (event.key === 'ArrowUp' && results.length > 0) {
      event.preventDefault();
      setActive((i) => (i <= 0 ? results.length - 1 : i - 1));
    } else if (event.key === 'Enter' && active >= 0) {
      const chosen = results[active];
      if (chosen) {
        event.preventDefault();
        pick(chosen);
      }
    } else if (event.key === 'Escape') {
      setOpen(false);
      setActive(-1);
    }
  };

  const expanded = results.length > 0;
  return (
    <div className={styles.combo}>
      <div className={styles.field}>
      <label className={styles.fieldLabel}>
        <span className={styles.tag}>{tag}</span>
        <input
          ref={inputRef}
          className={styles.input}
          value={value}
          onChange={(e) => {
            onChange(e.target.value);
            setOpen(true);
            setActive(-1);
          }}
          onKeyDown={onKeyDown}
          onBlur={() => {
            setOpen(false);
          }}
          placeholder={placeholder}
          aria-label={label}
          role="combobox"
          aria-expanded={expanded}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 ? `${listId}-${String(active)}` : undefined}
          autoComplete="off"
          spellCheck={false}
        />
        {hint && !open && <span className={styles.hint}>{hint}</span>}
      </label>
      {value && (
        <button
          type="button"
          className={styles.clear}
          aria-label={t`Clear ${tag}`}
          onClick={() => {
            onChange('');
            setOpen(false);
            onClear();
            inputRef.current?.focus();
          }}
        >
          ×
        </button>
      )}
      </div>
      {expanded && (
        <ul id={listId} role="listbox" aria-label={t`Suggestions`} className={styles.listbox}>
          {results.map((result, i) => {
            // Не сеть: обычный шрифт и пометка, что это.
            const kind = result.type === 'city' ? t`City` : result.type === 'cable' ? t`Cable` : null;
            return (
            <li
              key={`${result.type}:${result.id}`}
              id={`${listId}-${String(i)}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? styles.optionActive : styles.option}
              onMouseDown={(e) => {
                e.preventDefault(); // не терять фокус поля до выбора
                pick(result);
              }}
            >
              <span className={kind ? styles.optionPlace : styles.optionLabel}>
                {result.label}
                {kind && <span className={styles.kind}>{kind}</span>}
              </span>
              {result.sublabel && <span className={styles.optionSub}>{result.sublabel}</span>}
            </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
