import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Психологическая платформа в Казани",
  description:
    "Подбор психолога и запись на консультацию в Казани: онлайн или очно.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ru">
      <body>{children}</body>
    </html>
  );
}
