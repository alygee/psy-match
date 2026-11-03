"use client";

import { FormEvent, useState } from "react";

import { apiRequest } from "@/lib/api";

export default function ChangePasswordPage() {
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setStatus("");
    const form = new FormData(event.currentTarget);
    const newPassword = String(form.get("new_password"));
    if (newPassword !== form.get("confirm_password")) {
      setError("Новые пароли не совпадают.");
      return;
    }
    setSubmitting(true);
    try {
      await apiRequest<void>("/auth/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          current_password: form.get("current_password"),
          new_password: newPassword,
        }),
      });
      setStatus("Пароль обновлён. Теперь войдите с новым паролем.");
      event.currentTarget.reset();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Не удалось сменить пароль.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="workspace">
      <section className="panel panel--narrow">
        <div className="landing__eyebrow">Первый вход</div>
        <h1>Задайте новый пароль</h1>
        <p className="panel__intro">Временный пароль действует только до этой смены.</p>
        <form className="form" onSubmit={handleSubmit}>
          <label className="field">Текущий пароль<input autoComplete="current-password" name="current_password" required type="password" /></label>
          <label className="field">Новый пароль<input autoComplete="new-password" minLength={12} name="new_password" required type="password" /></label>
          <label className="field">Повторите новый пароль<input autoComplete="new-password" minLength={12} name="confirm_password" required type="password" /></label>
          {error && <p className="form__error" role="alert">{error}</p>}
          {status && <p className="form__success" role="status">{status}</p>}
          <button className="button" disabled={submitting} type="submit">{submitting ? "Сохраняем…" : "Сменить пароль"}</button>
        </form>
      </section>
    </main>
  );
}
