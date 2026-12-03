import { redirect } from "next/navigation";
import { DueDateForm } from "@/components/editor/DueDateForm";
import { copy } from "@/lib/copy";
import { getOwnerRegistry } from "@/lib/owner";

export const metadata = {
  title: copy.editor.dueDate.title,
  robots: { index: false, follow: false },
};

export default async function DueDatePage() {
  const state = await getOwnerRegistry();
  if (!state.signedIn) redirect("/editor/enter");
  if (!state.registry) redirect("/editor/new");

  return (
    <DueDateForm
      coupleNames={state.registry.coupleNames}
      dueDate={state.registry.dueDate}
    />
  );
}
