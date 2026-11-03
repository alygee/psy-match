"use client";

import { FormEvent, useEffect, useState } from "react";

import { apiRequest } from "@/lib/api";

import AdminSlotEditor from "@/features/schedule/admin-slot-editor";

interface Profile {
  slug: string;
  display_name: string;
  bio: string;
  price_rub: number;
  formats: string[];
  neighborhood: string;
  exact_address: string;
}

export default function ProfileEditor({ psychologistId }: { psychologistId: string }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");

  useEffect(() => {
    let active = true;
    apiRequest<Profile>(`/admin/psychologists/${psychologistId}`)
      .then((data) => {
        if (active) setProfile(data);
      })
      .catch(() => {
        if (active) setError("Не удалось загрузить профиль.");
      });
    return () => { active = false; };
  }, [psychologistId]);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile) return;
    setError("");
    setStatus("");
    const form = new FormData(event.currentTarget);
    const data = {
      display_name: form.get("display_name"),
      slug: form.get("slug"),
      bio: form.get("bio"),
      price_rub: Number(form.get("price_rub")),
      formats: form.getAll("formats").map(String),
      neighborhood: form.get("neighborhood"),
      exact_address: form.get("exact_address"),
    };
    try {
      const body = await apiRequest<Profile>(`/admin/psychologists/${psychologistId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      setProfile(body);
      setStatus("Изменения сохранены");
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Не удалось сохранить изменения.");
    }
  }

  if (error && !profile) {
    return <main className="workspace"><section className="panel"><p role="alert">{error}</p></section></main>;
  }
  if (!profile) {
    return <main className="workspace"><section className="panel"><p>Загружаем профиль…</p></section></main>;
  }

  return (
    <main className="workspace">
      <section className="panel">
        <div className="landing__eyebrow">Управление платформой</div>
        <h1>Профиль психолога</h1>
        <form className="form form--grid" onSubmit={saveProfile}>
          <label className="field">Имя в профиле<input defaultValue={profile.display_name} name="display_name" required /></label>
          <label className="field">Ссылка профиля<input defaultValue={profile.slug} name="slug" required /></label>
          <label className="field">Цена консультации, ₽<input defaultValue={profile.price_rub} min="1" name="price_rub" required type="number" /></label>
          <fieldset className="field field--choices">
            <legend>Формат консультаций</legend>
            <label><input defaultChecked={profile.formats.includes("online")} name="formats" type="checkbox" value="online" /> Онлайн</label>
            <label><input defaultChecked={profile.formats.includes("offline")} name="formats" type="checkbox" value="offline" /> Очно</label>
          </fieldset>
          <label className="field field--wide">Описание профиля<textarea defaultValue={profile.bio} name="bio" rows={5} /></label>
          <label className="field">Район или станция метро<input defaultValue={profile.neighborhood} name="neighborhood" required /></label>
          <label className="field">Точный адрес кабинета<input defaultValue={profile.exact_address} name="exact_address" required /></label>
          {error && <p className="form__error field--wide" role="alert">{error}</p>}
          <button className="button field--wide" type="submit">Сохранить изменения</button>
        </form>
        {status && <p className="form__success" role="status">{status}</p>}
        <AdminSlotEditor psychologistId={psychologistId} />
      </section>
    </main>
  );
}
