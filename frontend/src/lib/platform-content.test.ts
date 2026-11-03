import { describe, expect, it } from "vitest";

import { platformHeading } from "./platform-content";

describe("platform landing content", () => {
  it("names the psychology platform and its launch city", () => {
    expect(platformHeading).toBe("Психологическая платформа в Казани");
  });
});
