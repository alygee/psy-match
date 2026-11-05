import type { Metadata } from "next";
import { Literata, Onest } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const serif = Literata({ subsets: ["latin", "cyrillic"], variable: "--font-serif", display: "swap" });
const sans = Onest({ subsets: ["latin", "cyrillic"], variable: "--font-body", display: "swap" });

export const metadata: Metadata = {
  title: "Психологическая платформа в Казани",
  description:
    "Подбор психолога и запись на консультацию в Казани: онлайн или очно.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ru" className={`${serif.variable} ${sans.variable}`}>
      <body>
        <a className="skip-link" href="#content">Перейти к содержанию</a>
        <header className="site-header">
          <Link className="site-header__brand" href="/">
            <span className="site-header__mark" aria-hidden="true" />
            Психологи Казани
          </Link>
          <nav className="site-header__nav" aria-label="Основная навигация">
            <Link href="/">Специалисты</Link>
            <Link href="/login">Вход для психологов</Link>
          </nav>
        </header>
        <div id="content">{children}</div>
        <footer className="site-footer">
          <Link href="/privacy">Политика обработки персональных данных</Link>
        </footer>
      </body>
    </html>
  );
}
