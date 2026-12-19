// Строка поиска маршрута: точки A и B с подсказками, обмен местами, «Show route».
import { Trans, useLingui } from '@lingui/react/macro';
import { useState, type SubmitEvent } from 'react';

import { EndpointField } from './EndpointField';
import styles from './SearchBar.module.css';
import type { SearchResult } from './useSearch';

interface Props {
  a: string;
  b: string;
  /** Во что разрешены точки по ответу API: «AS8551 · Bezeq International». */
  hintA: string | null;
  hintB: string | null;
  onSubmit: (a: string, b: string) => void;
  /** «×» в поле: точка убирается из маршрута. */
  onClear: (side: 'A' | 'B') => void;
  /** «Reset»: убрать обе точки и вернуться к началу. */
  onReset: () => void;
  /** В подсказках выбран город (не сеть). */
  onPlace: (result: SearchResult) => void;
  /** В подсказках выбран подводный кабель. */
  onCable: (cableId: string) => void;
}

export function SearchBar({ a, b, hintA, hintB, onSubmit, onClear, onReset, onPlace, onCable }: Props) {
  const { t } = useLingui();
  const [valueA, setValueA] = useState(a);
  const [valueB, setValueB] = useState(b);

  // Поля следуют за URL (назад/вперёд, выбор примера, ссылка на маршрут): подстройка во время рендера.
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

  // Название кабеля — не точка: после выбора в поле возвращается прежнее значение.
  return (
    <form className={styles.form} onSubmit={submit} role="search">
      <EndpointField
        tag="A"
        value={valueA}
        onChange={setValueA}
        placeholder={t`IP, prefix or AS`}
        label={t`Source endpoint A`}
        hint={valueA === a ? hintA : null}
        onClear={() => { onClear('A'); }}
        onPlace={onPlace}
        onCable={(id) => { setValueA(a); onCable(id); }}
      />
      <button type="button" className={styles.swap} onClick={swap} aria-label={t`Swap A and B`}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
          <path d="M7 7h12l-3-3M17 17H5l3 3" />
        </svg>
      </button>
      <EndpointField
        tag="B"
        value={valueB}
        onChange={setValueB}
        placeholder={t`IP or prefix`}
        label={t`Destination endpoint B`}
        hint={valueB === b ? hintB : null}
        onClear={() => { onClear('B'); }}
        onPlace={onPlace}
        onCable={(id) => { setValueB(b); onCable(id); }}
      />
      <button type="submit" className={styles.submit} disabled={!valueA.trim() || !valueB.trim()}>
        <Trans>Show route</Trans>
      </button>
      {(valueA || valueB) && (
        <button
          type="button"
          className={styles.reset}
          title={t`Clear both endpoints`}
          onClick={() => {
            // Набранное, но не отправленное, в URL не попало — поля очищаются и сами.
            setValueA('');
            setValueB('');
            onReset();
          }}
        >
          <Trans>Reset</Trans>
        </button>
      )}
    </form>
  );
}
