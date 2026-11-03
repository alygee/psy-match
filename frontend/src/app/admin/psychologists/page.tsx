"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

interface ProfileSummary {
  user_id: number;
  slug: string;
  display_name: string;
  price_rub: number;
  neighborhood: string;
  status: string;
}

interface InviteResult {
  id: number;
  email: string;
  temporary_password: string;
  profile: { id: number; status: string; slug: string };
}

export default function PsychologistsAdminPage() {
  const [invite, setInvite] = useState<InviteResult | null>(null);
  const [profiles, setProfiles] = useState<ProfileSummary[]>([]);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function loadProfiles() {
    try {
      setProfiles(await apiRequest<ProfileSummary[]>("/admin/psychologists"));
    } catch {
      setError("Не удалось загрузить список психологов. Проверьте вход в кабинет.");
    }
  }

  useEffect(() => {
    let active = true;
    apiRequest<ProfileSummary[]>("/admin/psychologists")
      .then((items) => {
        if (active) setProfiles(items);
      })
      .catch(() => {
        if (active) setError("Не удалось загрузить список психологов. Проверьте вход в кабинет.");
      });
    return () => { active = false; };
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setStatus("");
    setInvite(null);
    setSubmitting(true);
    const form = new FormData(event.currentTarget);
    const formats = form.getAll("formats").map(String);
    try {
      const body = await apiRequest<InviteResult>("/admin/psychologists", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: form.get("email"),
          display_name: form.get("display_name"),
          slug: form.get("slug"),
          price_rub: Number(form.get("price_rub")),
          formats,
          neighborhood: form.get("neighborhood"),
          exact_address: form.get("exact_address"),
        }),
      });
      setInvite(body);
      event.currentTarget.reset();
      void loadProfiles();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Не удалось создать профиль.");
    } finally {
      setSubmitting(false);
    }
  }

  async function publishProfile() {
    if (!invite) return;
    setError("");
    try {
      await apiRequest(`/admin/psychologists/${invite.id}/publish`, { method: "POST" });
      setStatus("Профиль опубликован");
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Не удалось опубликовать профиль.");
    }
  }

  return (
    <main className="workspace">
      <section className="panel">
        <div className="landing__eyebrow">Управление платформой</div>
        <h1>Психологи</h1>
        <p className="panel__intro">
          Создайте учётную запись и черновик профиля. Перед публикацией проверьте сведения специалиста.{" "}
          <Link href="/admin/requests">Заявки</Link>
        </p>
        <section className="profile-list" aria-label="Психологи на платформе">
          <h2>Профили</h2>
          {profiles.length === 0 && <p>Профилей пока нет.</p>}
          {profiles.map((profile) => (
            <article className="profile-row" key={profile.user_id}>
              <div>
                <h3>{profile.display_name}</h3>
                <p>{profile.price_rub.toLocaleString("ru-RU")} ₽ · {profile.neighborhood}</p>
                <span>{profile.status === "published" ? "Опубликован" : "Черновик"}</span>
              </div>
              <a href={`/admin/psychologists/${profile.user_id}`}>Открыть профиль {profile.display_name}</a>
            </article>
          ))}
        </section>
        <h2>Пригласить специалиста</h2>
        <form className="form form--grid" onSubmit={handleSubmit}>
          <label className="field">
            E-mail психолога
            <input autoComplete="email" name="email" required type="email" />
          </label>
          <label className="field">
            Имя в профиле
            <input name="display_name" required />
          </label>
          <label className="field">
            Ссылка профиля
            <input name="slug" pattern="[a-z0-9]+(-[a-z0-9]+)*" required />
          </label>
          <label className="field">
            Цена консультации, ₽
            <input min="1" name="price_rub" required type="number" />
          </label>
          <fieldset className="field field--choices">
            <legend>Формат консультаций</legend>
            <label><input defaultChecked name="formats" type="checkbox" value="online" /> Онлайн</label>
            <label><input name="formats" type="checkbox" value="offline" /> Очно</label>
          </fieldset>
          <label className="field">
            Район или станция метро
            <input name="neighborhood" required />
          </label>
          <label className="field field--wide">
            Точный адрес кабинета
            <input name="exact_address" required />
          </label>
          {error && <p className="form__error field--wide" role="alert">{error}</p>}
          <button className="button field--wide" disabled={submitting} type="submit">
            {submitting ? "Создаём…" : "Пригласить психолога"}
          </button>
        </form>
        {invite && (
          <section className="invite-result" aria-live="polite">
            <h2>Аккаунт создан</h2>
            <p>Передайте психологу временный пароль для первого входа:</p>
            <p><strong>{invite.temporary_password}</strong></p>
            <p>Профиль «{invite.profile.slug}» пока сохранён как черновик.</p>
            <a className="button button--secondary" href={`/admin/psychologists/${invite.id}`}>Редактировать профиль</a>
            <button className="button button--secondary" onClick={publishProfile} type="button">
              Опубликовать профиль
            </button>
          </section>
        )}
        {status && <p className="form__success" role="status">{status}</p>}
      </section>
    </main>
  );
}
