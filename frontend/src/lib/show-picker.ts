import type { MouseEvent } from "react";

/** Открывает нативный попап даты/времени по клику в любом месте поля, а не только по иконке. */
export function openNativePicker(event: MouseEvent<HTMLInputElement>): void {
  try {
    event.currentTarget.showPicker?.();
  } catch {
    // Старые браузеры или поле без пользовательского жеста — остаётся обычное поведение.
  }
}
