"use client";

import { ChangeEvent, FormEvent, useEffect, useState } from "react";

import { ApiError, apiRequest } from "@/lib/api";

import AdminSlotEditor from "@/features/schedule/admin-slot-editor";

interface Profile {
  slug: string;
  display_name: string;
  bio: string;
  price_rub: number;
  formats: string[];
  neighborhood: string;
  exact_address: string;
  photo_url: string | null;
  video_url: string | null;
}

/** Текст первой ошибки валидации FastAPI вместо «Request failed». */
function errorText(caught: unknown, fallback: string): string {
  if (caught instanceof ApiError) {
    const detail = (caught.body as { detail?: unknown } | undefined)?.detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg).replace(/^Value error, /, "");
    if (caught.message !== "Request failed") return caught.message;
  }
  return fallback;
}

export default function ProfileEditor({ psychologistId }: { psychologistId: string }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [photoBusy, setPhotoBusy] = useState(false);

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
      video_url: String(form.get("video_url") ?? "").trim() || null,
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
      setError(errorText(caughtError, "Не удалось сохранить изменения."));
    }
  }

  async function uploadPhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError("");
    setStatus("");
    setPhotoBusy(true);
    const body = new FormData();
    body.append("file", file);
    try {
      setProfile(await apiRequest<Profile>(`/admin/psychologists/${psychologistId}/photo`, { method: "POST", body }));
      setStatus("Фото обновлено");
    } catch (caughtError) {
      setError(errorText(caughtError, "Не удалось загрузить фото."));
    } finally {
      setPhotoBusy(false);
    }
  }

  async function removePhoto() {
    setError("");
    setStatus("");
    setPhotoBusy(true);
    try {
      setProfile(await apiRequest<Profile>(`/admin/psychologists/${psychologistId}/photo`, { method: "DELETE" }));
      setStatus("Фото удалено");
    } catch (caughtError) {
      setError(errorText(caughtError, "Не удалось удалить фото."));
    } finally {
      setPhotoBusy(false);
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
        <div className="photo-editor">
          {profile.photo_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img alt={`Фото: ${profile.display_name}`} className="photo-editor__preview" src={profile.photo_url} />
          ) : (
            <div className="avatar avatar--large photo-editor__preview" aria-hidden="true">{profile.display_name.slice(0, 1)}</div>
          )}
          <div className="photo-editor__controls">
            <p className="photo-editor__title">Фото в профиле</p>
            <p className="panel__intro">JPG, PNG или WebP до 8 МБ. Лучше портрет при дневном свете, лицо по центру. Метаданные и геометка удаляются.</p>
            <div className="manage-actions__row">
              <label className={`button button--secondary${photoBusy ? " is-busy" : ""}`}>
                {photoBusy ? "Загружаем…" : profile.photo_url ? "Заменить фото" : "Загрузить фото"}
                <input accept="image/jpeg,image/png,image/webp" className="visually-hidden" disabled={photoBusy} onChange={uploadPhoto} type="file" />
              </label>
              {profile.photo_url && (
                <button className="link-button link-button--danger" disabled={photoBusy} onClick={removePhoto} type="button">Удалить фото</button>
              )}
            </div>
          </div>
        </div>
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
          <label className="field field--wide">
            Видеознакомство
            <input defaultValue={profile.video_url ?? ""} name="video_url" placeholder="https://youtu.be/… , rutube.ru/video/… или vkvideo.ru/video…" type="url" />
            <span className="field__hint">Короткое видео, где психолог рассказывает о себе. Оставьте пустым, если видео нет.</span>
          </label>
          {error && <p className="form__error field--wide" role="alert">{error}</p>}
          <button className="button field--wide" type="submit">Сохранить изменения</button>
        </form>
        {status && <p className="form__success" role="status">{status}</p>}
        <AdminSlotEditor psychologistId={psychologistId} />
      </section>
    </main>
  );
}
