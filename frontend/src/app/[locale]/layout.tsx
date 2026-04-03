import {NextIntlClientProvider, useMessages} from 'next-intl';
import {ReactNode} from 'react';
import '../globals.css';
import AuthGuard from '@/components/AuthGuard';

type Props = {
  children: ReactNode;
  params: {locale: string};
};

export default function LocaleLayout({children, params: {locale}}: Props) {
  const messages = useMessages();
  const dir = locale === 'ar' ? 'rtl' : 'ltr';

  return (
    <html lang={locale} dir={dir}>
      <body className="min-h-screen bg-slate-900 text-slate-100 antialiased">
        <NextIntlClientProvider locale={locale} messages={messages}>
          <AuthGuard>
            {children}
          </AuthGuard>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
