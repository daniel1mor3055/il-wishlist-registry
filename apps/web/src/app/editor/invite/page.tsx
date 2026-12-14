import { EditorFrame } from "@/components/editor/EditorFrame";
import { Button } from "@/components/ui/Button";
import { apiFetch } from "@/lib/bff";
import { copy } from "@/lib/copy";

type ListCard = {
  names: string;
  itemCount: number;
  published: boolean;
};

type InvitePreview = {
  inviterNames: string;
  registryTitle: string;
  email: string;
  itemCount: number;
  published: boolean;
  existingList: ListCard | null;
};

type Props = { searchParams: Promise<{ token?: string; expired?: string }> };

export const metadata = {
  title: copy.editor.invite.title,
  robots: { index: false, follow: false },
};

export default async function InvitePage({ searchParams }: Props) {
  const { token, expired } = await searchParams;
  if (!token || expired === "1") return <InviteExpired />;

  const response = await apiFetch("/api/v1/auth/invites/lookup", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!response.ok) return <InviteExpired />;
  const preview = (await response.json()) as InvitePreview;

  if (preview.existingList) {
    return (
      <EditorFrame
        wide
        title={copy.editor.invite.choiceTitle}
        lead={copy.editor.invite.joinLead(preview.inviterNames)}
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <ChoiceCard
            title={copy.editor.invite.joinTheirs(preview.inviterNames)}
            count={preview.itemCount}
            published={preview.published}
            note={copy.editor.invite.joinNote}
            token={token}
            keep="theirs"
            action={copy.editor.invite.joinTheirs(preview.inviterNames)}
          />
          <ChoiceCard
            title={copy.editor.invite.keepMine}
            count={preview.existingList.itemCount}
            published={preview.existingList.published}
            note={copy.editor.invite.keepNote}
            token={token}
            keep="mine"
            action={copy.editor.invite.keepMine}
            secondary
          />
        </div>
      </EditorFrame>
    );
  }

  return (
    <EditorFrame
      title={copy.editor.invite.joinLead(preview.inviterNames)}
      lead={copy.editor.invite.joinHint}
    >
      <div className="rounded-sheet bg-paper p-5 shadow-lift-md lg:p-8">
        <p className="text-copy text-charcoal">
          {listFacts(preview.itemCount, preview.published)}
        </p>
        <p className="mt-2 text-fine text-slate">
          {copy.editor.invite.forAddress}{" "}
          <span className="ltr-token" dir="ltr">
            {preview.email}
          </span>
        </p>
        <form className="mt-5" action="/editor/invite/accept" method="post">
          <input type="hidden" name="token" value={token} />
          <input type="hidden" name="keep" value="theirs" />
          <Button fit>{copy.editor.invite.join}</Button>
        </form>
      </div>
    </EditorFrame>
  );
}

function ChoiceCard({
  title,
  count,
  published,
  note,
  token,
  keep,
  action,
  secondary = false,
}: {
  title: string;
  count: number;
  published: boolean;
  note: string;
  token: string;
  keep: "theirs" | "mine";
  action: string;
  secondary?: boolean;
}) {
  return (
    <article className="flex flex-col rounded-sheet bg-paper p-5 shadow-lift-md lg:p-6">
      <h2 className="text-title font-medium text-graphite">{title}</h2>
      <p className="mt-2 text-copy text-charcoal">{listFacts(count, published)}</p>
      <p className="mt-3 text-fine text-slate">{note}</p>
      <form className="mt-auto pt-5" action="/editor/invite/accept" method="post">
        <input type="hidden" name="token" value={token} />
        <input type="hidden" name="keep" value={keep} />
        <Button variant={secondary ? "secondary" : "primary"}>{action}</Button>
      </form>
    </article>
  );
}

function listFacts(count: number, published: boolean) {
  const state = published ? copy.editor.invite.open : copy.editor.invite.draft;
  return `${copy.editor.invite.count(count)} · ${state}`;
}

function InviteExpired() {
  return (
    <EditorFrame
      title={copy.editor.invite.expiredTitle}
      lead={copy.editor.invite.expiredBody}
    >
      <Button href="/editor/enter" fit>
        {copy.editor.invite.enter}
      </Button>
    </EditorFrame>
  );
}
