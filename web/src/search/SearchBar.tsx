// Строка поиска маршрута: точки A и B, обмен местами, «Show route».
import { useState, type SubmitEvent } from 'react';

import styles from './SearchBar.module.css';

interface Props {
  a: string;
  b: string;
  /** Во что разрешены точки по ответу API: «AS8551 · Bezeq International». */
  hintA: string | null;
  hintB: string | null;
  onSubmit: (a: string, b: string) => void;
}

export function SearchBar({ a, b, hintA, hintB, onSubmit }: Props) {
  const [valueA, setValueA] = useState(a);
  const [valueB, setValueB] = useState(b);

  // Поля следуют за URL (назад/вперёд, выбор примера): подстройка во время рендера.
  const [synced, setSynced] = useState(`${a}|${b}`);
  if (synced !== `${a}|${b}`) {
    setSynced(`${a}|${b}`);
    setValueA(a);
    setValueB(b);
  }

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit(valueA.trim(), valueB.trim());
  };
  const swap = () => {
    setValueA(valueB);
    setValueB(valueA);
  };

  return (
    <form className={styles.form} onSubmit={submit} role="search">
      <label className={styles.field}>
        <span className={styles.tag}>A</span>
        <input
          className={styles.input}
          value={valueA}
          onChange={(e) => {
            setValueA(e.target.value);
          }}
          placeholder="IP, prefix or AS"
          aria-label="Source endpoint A"
          spellCheck={false}
        />
        {hintA && valueA === a && <span className={styles.hint}>{hintA}</span>}
      </label>
      <button type="button" className={styles.swap} onClick={swap} aria-label="Swap A and B">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <path d="M7 7h12l-3-3M17 17H5l3 3" />
        </svg>
      </button>
      <label className={styles.field}>
        <span className={styles.tag}>B</span>
        <input
          className={styles.input}
          value={valueB}
          onChange={(e) => {
            setValueB(e.target.value);
          }}
          placeholder="IP or prefix"
          aria-label="Destination endpoint B"
          spellCheck={false}
        />
        {hintB && valueB === b && <span className={styles.hint}>{hintB}</span>}
      </label>
      <button type="submit" className={styles.submit} disabled={!valueA.trim() || !valueB.trim()}>
        Show route
      </button>
    </form>
  );
}
