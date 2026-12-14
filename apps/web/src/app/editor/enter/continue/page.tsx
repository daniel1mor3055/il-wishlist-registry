import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { EditorFrame } from "@/components/editor/EditorFrame";
import { EnterArch } from "@/components/illustrations/EnterArch";
import { Button } from "@/components/ui/Button";
import { copy } from "@/lib/copy";

type Props = { searchParams: Promise<{ token?: string | string[] }> };

export const metadata: Metadata = {
  title: copy.editor.enter.continueTitle,
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default async function ContinuePage({ searchParams }: Props) {
  const { token } = await searchParams;
  if (typeof token !== "string" || !token) redirect("/editor/enter?dead=1");

  return (
    <EditorFrame
      title={copy.editor.enter.continueTitle}
      lead={copy.editor.enter.continueBody}
      illustration={<EnterArch />}
      narrow
    >
      <form
        method="post"
        action="/editor/session"
        className="rounded-sheet bg-paper shadow-lift-md"
      >
        <input type="hidden" name="token" value={token} />
        <div className="px-5 py-5 lg:px-8 lg:py-6">
          <Button type="submit" testId="continue-sign-in">
            {copy.editor.enter.continueCta}
          </Button>
        </div>
      </form>
    </EditorFrame>
  );
}
