"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { ApiError, apiRequest } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    const form = new FormData(event.currentTarget);
    try {
      const user = await apiRequest<{ role: string; requires_password_change: boolean }>(
        "/auth/login",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: form.get("email"),
            password: form.get("password"),
          }),
        },
      );
      if (user.requires_password_change) {
        router.push("/change-password");
      } else {
        router.push(user.role === "admin" ? "/admin/psychologists" : "/psychologist/schedule");
      }
    } catch (caughtError) {
      setError(
        caughtError instanceof ApiError && caughtError.status === 401
          ? "Не удалось войти. Проверьте e-mail и пароль."
          : "Сервис временно недоступен. Попробуйте ещё раз.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="workspace">
      <section className="panel panel--narrow">
        <div className="landing__eyebrow">Для психологов и администраторов</div>
        <h1>Вход для команды</h1>
        <form className="form" onSubmit={handleSubmit}>
          <label className="field">
            E-mail
            <input autoComplete="username" name="email" required type="email" />
          </label>
          <label className="field">
            Пароль
            <input autoComplete="current-password" name="password" required type="password" />
          </label>
          {error && <p className="form__error" role="alert">{error}</p>}
          <button className="button" disabled={submitting} type="submit">
            {submitting ? "Входим…" : "Войти"}
          </button>
        </form>
      </section>
    </main>
  );
}
