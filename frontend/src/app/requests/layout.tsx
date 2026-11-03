import type { Metadata } from "next";

// Страницы заявок не индексируются и не передают токен в Referer.
export const metadata: Metadata = {
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default function RequestsLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return children;
}
