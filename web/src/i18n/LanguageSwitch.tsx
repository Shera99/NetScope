// Переключатель языка в шапке (решение владельца 2026-12-20): EN и RU. Подписи — коды языков
// и их собственные названия, поэтому не переводятся: русский должен узнать и тот, кто не
// читает по-английски.
import { useLingui } from '@lingui/react/macro';
import { useNavigate } from '@tanstack/react-router';

import { chooseLocale, LOCALES, type Locale } from './i18n';
import styles from './LanguageSwitch.module.css';

const NAMES: Record<Locale, string> = { en: 'English', ru: 'Русский' };

export function LanguageSwitch() {
  const { t, i18n } = useLingui();
  const navigate = useNavigate();

  const choose = (locale: Locale) => {
    void chooseLocale(locale).then((applied) => {
      // ?lang= сильнее сохранённого выбора: оставшись в адресе, он вернул бы прежний язык.
      if (applied) void navigate({ to: '.', search: (prev) => ({ ...prev, lang: undefined }), replace: true });
    });
  };

  return (
    <div role="radiogroup" aria-label={t`Language`} className={styles.switch}>
      {LOCALES.map((locale) => (
        <button
          key={locale}
          type="button"
          role="radio"
          lang={locale}
          aria-checked={i18n.locale === locale}
          aria-label={NAMES[locale]}
          title={NAMES[locale]}
          onClick={() => { choose(locale); }}
        >
          {locale.toUpperCase()}
        </button>
      ))}
    </div>
  );
}
