import { describe, expect, it } from "vitest";

import { timeLeft } from "./sla";

describe("timeLeft", () => {
  const now = new Date("2030-01-01T07:00:00Z");

  it("formats hours and minutes", () => {
    expect(timeLeft("2030-01-01T09:15:30Z", now)).toBe("2 ч 15 мин");
  });

  it("formats minutes only", () => {
    expect(timeLeft("2030-01-01T07:12:00Z", now)).toBe("12 мин");
  });

  it("returns null after the deadline", () => {
    expect(timeLeft("2030-01-01T06:59:00Z", now)).toBeNull();
  });
});
