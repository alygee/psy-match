import { platformHeading } from "@/lib/platform-content";

export default function Home() {
  return (
    <main className="landing">
      <div className="landing__eyebrow">Психологическая помощь в Казани</div>
      <h1>{platformHeading}</h1>
      <p>
        Выберите специалиста, познакомьтесь с его подходом и отправьте запрос
        на удобное время.
      </p>
    </main>
  );
}
