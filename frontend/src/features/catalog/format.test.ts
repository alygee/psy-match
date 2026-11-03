import { describe, expect, it } from "vitest";

import { dayRange, maskRuDate, parseRuDate, formatDate, formatDayLabel, formatSlotRange, formatSlotTime } from "./format";

describe("date formatting (DD.MM.YYYY, Moscow time)", () => {
  it("formats date", () => expect(formatDate("2026-11-04T07:00:00Z")).toBe("04.11.2026"));
  it("formats slot time", () => expect(formatSlotTime("2026-11-04T07:00:00Z")).toBe("04.11.2026, 10:00"));
  it("uses Moscow day boundary", () => expect(formatDate("2026-11-04T22:30:00Z")).toBe("05.11.2026"));
  it("formats day label", () => expect(formatDayLabel("2026-11-04T07:00:00Z")).toBe("Среда, 04.11.2026"));
  it("formats same-day range", () =>
    expect(formatSlotRange("2026-11-04T07:00:00Z", "2026-11-04T07:50:00Z")).toBe("04.11.2026, 10:00–10:50"));
  it("formats overnight range", () =>
    expect(formatSlotRange("2026-11-04T20:30:00Z", "2026-11-04T21:30:00Z")).toBe("04.11.2026, 23:30–05.11.2026, 00:30"));
});

describe("ru date input", () => {
  it("masks digits", () => expect(maskRuDate("04112026")).toBe("04.11.2026"));
  it("masks partial", () => expect(maskRuDate("041")).toBe("04.1"));
  it("parses ru date", () => expect(parseRuDate("04.11.2026")).toBe("2026-11-04"));
  it("rejects impossible date", () => expect(parseRuDate("31.02.2026")).toBeNull());
  it("builds Kazan day range", () =>
    expect(dayRange("04.11.2026")).toEqual({ from: "2026-11-03T21:00:00.000Z", to: "2026-11-04T21:00:00.000Z" }));
});
