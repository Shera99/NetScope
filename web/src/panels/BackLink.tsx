// Выход из карточки, сравнения, источников и политики к маршруту. Ссылка — чтобы открывалась
// и в новой вкладке; обычное нажатие возвращает по истории, а не добавляет в неё запись.
import { Trans } from '@lingui/react/macro';
import { Link } from '@tanstack/react-router';

import { useBack } from '../app/useBack';
import styles from './RoutePanel.module.css';

export function BackLink({ hasRoute }: { hasRoute: boolean }) {
  const { close } = useBack();
  return (
    <Link
      to="/"
      search={(prev) => prev}
      className={styles.back}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        close();
      }}
    >
      {hasRoute ? <Trans>← Back to the route</Trans> : <Trans>← Close</Trans>}
    </Link>
  );
}
