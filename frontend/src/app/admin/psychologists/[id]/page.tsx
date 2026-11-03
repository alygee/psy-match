import ProfileEditor from "./profile-editor";

export default async function PsychologistProfilePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ProfileEditor psychologistId={id} />;
}
