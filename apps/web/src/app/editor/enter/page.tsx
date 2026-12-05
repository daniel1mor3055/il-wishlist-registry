import Link from "next/link";
import { EditorFrame } from "@/components/editor/EditorFrame";
import { EnterForm } from "@/components/editor/EnterForm";
import { EnterArch } from "@/components/illustrations/EnterArch";
import { copy } from "@/lib/copy";

type Props = { searchParams: Promise<{ dead?: string }> };

export const metadata = {
  title: copy.editor.enter.title,
  robots: { index: false, follow: false },
};

/** A spent or expired link returns here with `dead=1` (the session route sets the cookie). */
export default async function EnterPage({ searchParams }: Props) {
  const { dead } = await searchParams;

  return (
    <EditorFrame
      title={copy.editor.enter.title}
      lead={copy.editor.enter.body}
      illustration={<EnterArch />}
      narrow
    >
      <EnterForm deadLink={dead === "1"} />
      <p className="mt-6 text-center">
        <Link
          href="/privacy"
          data-testid="privacy-link"
          className="focus-ring inline-flex min-h-11 items-center rounded-pill px-2 text-fine text-slate underline hover:text-graphite"
        >
          {copy.privacy.title}
        </Link>
      </p>
    </EditorFrame>
  );
}
