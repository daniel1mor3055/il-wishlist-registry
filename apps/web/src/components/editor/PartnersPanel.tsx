"use client";

import { useState, useTransition } from "react";
import {
  cancelPartnerInvite,
  invitePartner,
  leavePartners,
  removePartner,
  resendPartnerInvite,
} from "@/app/editor/actions";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { SavedStatus } from "@/components/ui/SavedStatus";
import { Icon } from "@/components/ui/Sprite";
import { TextField } from "@/components/ui/TextField";
import { copy } from "@/lib/copy";

const t = copy.editor.partners;

export type PartnerMember = {
  id: string;
  email: string;
  role: "owner" | "partner";
  isYou: boolean;
};

type ActionResult = { ok: true } | { ok: false; error: string };

export function PartnersPanel({
  members,
  inviteEmail,
}: {
  members: PartnerMember[];
  inviteEmail: string | null;
}) {
  const you = members.find((member) => member.isYou);
  const youAreOwner = you ? you.role === "owner" : true;
  const hasPartner = members.some((member) => member.role === "partner");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<"invited" | "resent" | null>(null);
  const [removing, setRemoving] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [task, setTask] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  const fieldError = error === copy.editor.enter.invalidEmail ? error : null;

  function run(
    name: string,
    action: () => Promise<ActionResult>,
    flag: "invited" | "resent" | null,
  ) {
    setError(null);
    setSaved(null);
    setTask(name);
    startTransition(async () => {
      const result = await action();
      setTask(null);
      if (result.ok) {
        setSaved(flag);
        setRemoving(false);
        setEmail("");
      } else setError(result.error);
    });
  }

  const partner = members.find((member) => member.role === "partner");

  return (
    <div className="rounded-sheet bg-paper px-5 py-5 shadow-lift-md lg:px-8 lg:py-6">
      {error && !fieldError ? <Alert>{error}</Alert> : null}
      <ul>
        {members.map((member) => (
          <li
            key={member.id}
            className="flex min-h-16 items-center gap-3 border-b border-hairline py-3 last:border-b-0"
          >
            <span
              aria-hidden="true"
              className="grid size-10 shrink-0 place-items-center rounded-full bg-brand-softer text-brand-deep"
            >
              <Icon name="ic-people" className="size-5" />
            </span>
            <span className="min-w-0 flex-1">
              <span
                className="ltr-token block truncate text-copy font-medium text-graphite"
                dir="ltr"
              >
                {member.email}
              </span>
              <span className="mt-0.5 block text-fine text-slate">
                {member.isYou ? `${t.you} · ` : ""}
                {member.role === "owner" ? t.roleOwner : t.rolePartner}
              </span>
            </span>
            {youAreOwner && member.role === "partner" ? (
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setLeaving(false);
                  setRemoving(true);
                }}
                className="focus-ring inline-flex h-11 shrink-0 items-center rounded-pill px-4 text-copy font-medium text-alert-ink hover:bg-alert-wash motion-safe:transition-colors"
              >
                {t.remove}
              </button>
            ) : null}
          </li>
        ))}
      </ul>

      {removing && partner ? (
        <div className="mt-4 rounded-tile bg-cloud p-4 lg:p-5">
          <h2 className="text-title font-medium text-graphite">{t.removeTitle}</h2>
          <p className="mt-2 text-copy text-charcoal">{t.removeBody}</p>
          <div className="mt-5 flex flex-col gap-2 lg:flex-row lg:items-center">
            <Button
              type="button"
              variant="danger"
              fit
              pending={pending && task === "remove"}
              onClick={() => run("remove", () => removePartner(partner.id), null)}
            >
              {pending && task === "remove" ? t.removing : t.removeConfirm}
            </Button>
            {pending && task === "remove" ? null : (
              <Button type="button" variant="quiet" onClick={() => setRemoving(false)}>
                {t.cancel}
              </Button>
            )}
          </div>
        </div>
      ) : null}

      {inviteEmail ? (
        <div className="mt-5 border-t border-hairline pt-5">
          <h2 className="text-copy font-medium text-graphite">{t.pending}</h2>
          <p className="ltr-token mt-1 text-copy text-charcoal" dir="ltr">
            {inviteEmail}
          </p>
          <p className="mt-2 text-fine text-slate">{t.emailHint}</p>
          <div className="mt-4 flex flex-col gap-2 lg:flex-row lg:items-center">
            <Button
              type="button"
              fit
              pending={pending && task === "resend"}
              onClick={() => run("resend", resendPartnerInvite, "resent")}
            >
              {pending && task === "resend" ? t.resending : t.resend}
            </Button>
            <Button
              type="button"
              variant="quiet"
              disabled={pending}
              onClick={() => run("cancel", cancelPartnerInvite, null)}
            >
              {pending && task === "cancel" ? t.cancelling : t.cancelInvite}
            </Button>
            {saved === "invited" ? <SavedStatus>{t.invited}</SavedStatus> : null}
            {saved === "resent" ? <SavedStatus>{t.resent}</SavedStatus> : null}
          </div>
        </div>
      ) : null}

      {!hasPartner && !inviteEmail ? (
        <div className="mt-5 border-t border-hairline pt-5">
          <TextField
            label={t.emailLabel}
            type="email"
            dir="ltr"
            autoComplete="email"
            placeholder={t.emailPlaceholder}
            value={email}
            error={fieldError}
            hint={t.emailHint}
            onChange={setEmail}
          />
          <div className="mt-5 flex flex-col gap-3 lg:flex-row lg:items-center">
            <Button
              type="button"
              fit
              pending={pending && task === "invite"}
              onClick={() => run("invite", () => invitePartner(email), "invited")}
            >
              {pending && task === "invite" ? t.inviting : t.invite}
            </Button>
            {saved === "invited" ? <SavedStatus>{t.invited}</SavedStatus> : null}
          </div>
        </div>
      ) : null}

      {!youAreOwner ? (
        <div className="mt-5 border-t border-hairline pt-5">
          {leaving ? (
            <div>
              <h2 className="text-title font-medium text-graphite">{t.leaveTitle}</h2>
              <p className="mt-2 text-copy text-charcoal">{t.leaveBody}</p>
              <div className="mt-5 flex flex-col gap-2 lg:flex-row lg:items-center">
                <Button
                  type="button"
                  variant="danger"
                  fit
                  pending={pending && task === "leave"}
                  onClick={() => run("leave", leavePartners, null)}
                >
                  {pending && task === "leave" ? t.leaving : t.leaveConfirm}
                </Button>
                {pending && task === "leave" ? null : (
                  <Button type="button" variant="quiet" onClick={() => setLeaving(false)}>
                    {t.cancel}
                  </Button>
                )}
              </div>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => {
                setError(null);
                setRemoving(false);
                setLeaving(true);
              }}
              className="focus-ring inline-flex h-11 items-center rounded-pill px-4 text-copy font-medium text-alert-ink hover:bg-alert-wash motion-safe:transition-colors"
            >
              {t.leave}
            </button>
          )}
        </div>
      ) : null}
    </div>
  );
}
