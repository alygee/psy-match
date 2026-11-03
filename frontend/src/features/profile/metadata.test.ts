import { describe, expect, it } from "vitest";

import { buildProfileMetadata } from "./metadata";

const profile = {
  slug: "anna-smirnova",
  display_name: "Анна Смирнова",
  bio: "Работаю с тревогой и выгоранием. ".repeat(10),
  price_rub: 3500,
  formats: ["online" as const, "offline" as const],
  neighborhood: "Центр, м. Кремлёвская",
  photo_url: null,
  video_embed_url: null,
  next_available_at: null,
  slots: [],
};

describe("buildProfileMetadata", () => {
  it("test_metadata_exists_for_profile", () => {
    const metadata = buildProfileMetadata(profile, "https://example.ru");

    expect(metadata.title).toBe("Анна Смирнова — психолог в Казани");
    expect(metadata.description).toContain("3 500 ₽");
    expect(String(metadata.description).length).toBeLessThanOrEqual(160);
    expect(metadata.alternates?.canonical).toBe("https://example.ru/psychologists/anna-smirnova");
    expect(metadata.openGraph).toMatchObject({
      title: "Анна Смирнова — психолог в Казани",
      url: "https://example.ru/psychologists/anna-smirnova",
      type: "profile",
    });
  });
});
