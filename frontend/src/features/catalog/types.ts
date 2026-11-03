export type SlotFormat = "online" | "offline";

export type PublicSlot = {
  id: number;
  starts_at: string;
  ends_at: string;
  format: SlotFormat;
};

export type PublicPsychologist = {
  slug: string;
  display_name: string;
  bio: string;
  price_rub: number;
  formats: SlotFormat[];
  neighborhood: string;
  photo_url: string | null;
  video_embed_url: string | null;
  next_available_at: string | null;
};

export type PublicPsychologistProfile = PublicPsychologist & { slots: PublicSlot[] };
