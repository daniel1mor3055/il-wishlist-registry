import { redirect } from "next/navigation";
import { EditorFrame } from "@/components/editor/EditorFrame";
import { PaymentForm } from "@/components/editor/PaymentForm";
import { copy } from "@/lib/copy";
import { getOwnerRegistry } from "@/lib/owner";

export const metadata = {
  title: copy.editor.payment.title,
  robots: { index: false, follow: false },
};

type Props = {
  searchParams: Promise<{ setup?: string }>;
};

/** Opened only from the list: the hug row, or add Bit/PayBox, which also adds the envelope (D13, D41). */
export default async function PaymentPage({ searchParams }: Props) {
  const state = await getOwnerRegistry();
  if (!state.signedIn) redirect("/editor/enter");
  if (!state.registry) redirect("/editor/new");

  const { setup } = await searchParams;
  const isSetup = setup === "1";
  const hasFund = state.registry.items.some(
    (item) => item.isActive && item.kind === "fund",
  );
  const { bitHandle, payboxHandle, paymentDisplayName, coupleNames } = state.registry;

  return (
    <EditorFrame title={copy.editor.payment.title} lead={coupleNames} back="/editor">
      <PaymentForm
        bitHandle={bitHandle}
        payboxHandle={payboxHandle}
        paymentDisplayName={paymentDisplayName}
        coupleNames={coupleNames}
        requireNumber={isSetup || (!bitHandle && !payboxHandle)}
        needsEnvelope={isSetup && !hasFund}
        returnTo="/editor"
      />
    </EditorFrame>
  );
}
