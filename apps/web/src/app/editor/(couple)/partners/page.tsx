import { redirect } from "next/navigation";
import { EditorFrame } from "@/components/editor/EditorFrame";
import { PartnersPanel, type PartnerMember } from "@/components/editor/PartnersPanel";
import { copy } from "@/lib/copy";
import { getOwnerRegistry, ownerFetch } from "@/lib/owner";

type PartnersPayload = {
  members: (PartnerMember & { joinedAt: string })[];
  invite: { email: string; createdAt: string } | null;
};

export const metadata = {
  title: copy.editor.partners.title,
  robots: { index: false, follow: false },
};

export default async function PartnersPage() {
  const state = await getOwnerRegistry();
  if (!state.signedIn) redirect("/editor/enter");
  if (!state.registry) redirect("/editor/new");

  const partners = await ownerFetch<PartnersPayload>("/me/partners");
  if (!partners.ok) {
    if (partners.status === 401) redirect("/editor/enter");
    redirect("/editor/settings");
  }

  return (
    <EditorFrame
      title={copy.editor.partners.title}
      lead={copy.editor.partners.lead}
      back="/editor/settings"
    >
      <PartnersPanel
        members={partners.data.members}
        inviteEmail={partners.data.invite?.email ?? null}
      />
    </EditorFrame>
  );
}
