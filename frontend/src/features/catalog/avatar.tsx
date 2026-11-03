import { initials } from "./format";

/** Фото психолога или инициалы, если фото нет. */
export function Avatar({ name, photoUrl, large = false }: { name: string; photoUrl: string | null; large?: boolean }) {
  const className = `avatar${large ? " avatar--large" : ""}`;
  if (!photoUrl) {
    return <div className={className} aria-hidden="true">{initials(name)}</div>;
  }
  // Фото уже уменьшено и перекодировано в WebP на бэкенде, оптимизация next/image не нужна.
  // eslint-disable-next-line @next/next/no-img-element
  return <img alt="" className={`${className} avatar--photo`} loading="lazy" src={photoUrl} />;
}
