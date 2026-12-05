"use client";

import { useEffect, useId, useRef, useState, useTransition } from "react";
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
import { copy } from "@/lib/copy";

const t = copy.editor.partners;

export type PartnerMember = {
  id: string;
  email: string;
  role: "owner" | "partner";
  isYou: boolean;
};

type ActionResult = { ok: true } | { ok: false; error: string };
type Task = "invite" | "resend" | "cancel" | "remove" | "leave";
type Status = "invited" | "resent" | "cancelled";
type MenuItem = { label: string; onSelect: () => void; danger?: boolean };

function Spinner({ className = "size-5" }: { className?: string }) {
  return (
    <svg
      className={`spin ${className}`}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle
        cx="12"
        cy="12"
        r="8"
        stroke="currentColor"
        strokeWidth="2.4"
        opacity="0.35"
      />
      <path
        d="M12 4a8 8 0 0 1 8 8"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function PartnersPanel({
  members,
  inviteEmail,
}: {
  members: PartnerMember[];
  inviteEmail: string | null;
}) {
  const you = members.find((member) => member.isYou);
  const youAreOwner = you ? you.role === "owner" : true;
  const partner = members.find((member) => member.role === "partner");
  const slotFree = youAreOwner && !partner && !inviteEmail;

  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [confirm, setConfirm] = useState<"remove" | "leave" | null>(null);
  const [task, setTask] = useState<Task | null>(null);
  const [pending, startTransition] = useTransition();
  const busy = pending ? task : null;

  const fieldError = error === copy.editor.enter.invalidEmail ? error : null;

  function run(name: Task, action: () => Promise<ActionResult>, done: Status | null) {
    setError(null);
    setStatus(null);
    setTask(name);
    startTransition(async () => {
      const result = await action();
      setTask(null);
      if (result.ok) {
        setStatus(done);
        setConfirm(null);
        setEmail("");
      } else setError(result.error);
    });
  }

  function ask(kind: "remove" | "leave") {
    setError(null);
    setStatus(null);
    setConfirm(kind);
  }

  return (
    <div className="rounded-sheet bg-paper px-5 py-5 shadow-lift-md lg:px-8 lg:py-7">
      {error && !fieldError ? <Alert>{error}</Alert> : null}

      {slotFree ? (
        <InviteField
          email={email}
          error={fieldError}
          pending={busy === "invite"}
          onChange={setEmail}
          onSubmit={() => run("invite", () => invitePartner(email), "invited")}
        />
      ) : null}

      <h2
        className={`text-copy font-medium text-graphite ${
          slotFree ? "mt-6 border-t border-hairline pt-6 lg:mt-7 lg:pt-7" : ""
        }`}
      >
        {t.peopleTitle}
      </h2>

      <ul className="mt-2" data-testid="partners-people">
        {members.map((member) => {
          const items: MenuItem[] = [];
          if (member.role === "partner" && youAreOwner) {
            items.push({ label: t.remove, danger: true, onSelect: () => ask("remove") });
          }
          if (member.role === "partner" && member.isYou) {
            items.push({ label: t.leave, danger: true, onSelect: () => ask("leave") });
          }
          const owner = member.role === "owner";
          const kind = owner ? "owner" : "partner";
          const showConfirm = member.role === "partner" ? confirm : null;

          return (
            <PersonRow
              key={member.id}
              email={member.email}
              isYou={member.isYou}
              avatar={kind}
              role={owner ? t.roleOwner : t.roleEditor}
              items={items}
              busy={busy === "remove" || busy === "leave"}
            >
              {showConfirm === "remove" ? (
                <Confirm
                  title={t.removeTitle}
                  body={t.removeBody}
                  confirmLabel={t.removeConfirm}
                  pendingLabel={t.removing}
                  pending={busy === "remove"}
                  onConfirm={() => run("remove", () => removePartner(member.id), null)}
                  onCancel={() => setConfirm(null)}
                />
              ) : null}
              {showConfirm === "leave" ? (
                <Confirm
                  title={t.leaveTitle}
                  body={t.leaveBody}
                  confirmLabel={t.leaveConfirm}
                  pendingLabel={t.leaving}
                  pending={busy === "leave"}
                  onConfirm={() => run("leave", leavePartners, null)}
                  onCancel={() => setConfirm(null)}
                />
              ) : null}
            </PersonRow>
          );
        })}

        {inviteEmail ? (
          <PersonRow
            email={inviteEmail}
            isYou={false}
            avatar="invited"
            role={t.roleInvited}
            items={
              youAreOwner
                ? [
                    {
                      label: t.resend,
                      onSelect: () => run("resend", resendPartnerInvite, "resent"),
                    },
                    {
                      label: t.cancelInvite,
                      danger: true,
                      onSelect: () => run("cancel", cancelPartnerInvite, "cancelled"),
                    },
                  ]
                : []
            }
            busy={busy === "resend" || busy === "cancel"}
          />
        ) : null}
      </ul>

      {status ? (
        <div className="mt-4">
          <SavedStatus>
            {status === "invited"
              ? t.invited
              : status === "resent"
                ? t.resent
                : t.cancelled}
          </SavedStatus>
          {status !== "cancelled" ? (
            <p data-testid="spam-hint" className="mt-2 text-fine text-slate">
              {copy.editor.enter.spamHint}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function InviteField({
  email,
  error,
  pending,
  onChange,
  onSubmit,
}: {
  email: string;
  error: string | null;
  pending: boolean;
  onChange: (value: string) => void;
  onSubmit: () => void;
}) {
  const inputId = useId();
  const errorId = useId();

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (!pending) onSubmit();
      }}
    >
      <label htmlFor={inputId} className="block text-copy font-medium text-graphite">
        {t.inviteLabel}
      </label>
      <div className="mt-2.5 flex gap-2">
        <input
          id={inputId}
          type="email"
          dir="ltr"
          autoComplete="off"
          inputMode="email"
          placeholder={t.emailPlaceholder}
          value={email}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          onChange={(event) => onChange(event.target.value)}
          className={`ltr-token focus-ring h-14 min-w-0 flex-1 rounded-tile px-4 text-copy text-graphite outline-none placeholder:text-placeholder focus:bg-paper ${
            error ? "border-2 border-alert bg-alert-wash" : "bg-cloud"
          }`}
        />
        <button
          type="submit"
          disabled={pending}
          aria-busy={pending ? true : undefined}
          className={`flex h-14 shrink-0 items-center justify-center gap-2 rounded-pill bg-brand-deep px-6 text-copy font-medium text-paper shadow-lift-sm lg:px-8 ${
            pending
              ? ""
              : "press focus-ring hover:bg-brand-hover active:bg-brand-press motion-safe:transition-colors"
          }`}
        >
          {pending ? <Spinner /> : null}
          {pending ? t.inviting : t.invite}
        </button>
      </div>
      {error ? (
        <p
          id={errorId}
          role="alert"
          className="mt-2 text-fine font-medium text-alert-ink"
        >
          {error}
        </p>
      ) : null}
    </form>
  );
}

const avatarClass = {
  owner: "bg-brand-deep text-paper",
  partner: "bg-brand-soft text-brand-deep",
  invited: "border-2 border-dashed border-hairline-strong bg-paper text-slate",
};

function PersonRow({
  email,
  isYou,
  avatar,
  role,
  items,
  busy,
  children,
}: {
  email: string;
  isYou: boolean;
  avatar: keyof typeof avatarClass;
  role: string;
  items: MenuItem[];
  busy: boolean;
  children?: React.ReactNode;
}) {
  const invited = avatar === "invited";
  const emailId = useId();
  const at = email.lastIndexOf("@");

  return (
    <li data-testid={invited ? "partners-invite" : "partners-member"}>
      <div className="flex min-h-16 items-center gap-3 py-2">
        <span
          aria-hidden="true"
          className={`grid size-10 shrink-0 place-items-center rounded-full text-copy font-medium ${avatarClass[avatar]}`}
        >
          {email.charAt(0).toUpperCase()}
        </span>
        <p className="min-w-0 flex-1 text-copy [overflow-wrap:anywhere]">
          <span
            id={emailId}
            dir="ltr"
            className={invited ? "text-charcoal" : "font-medium text-graphite"}
          >
            {email.slice(0, at + 1)}
            <wbr />
            {email.slice(at + 1)}
          </span>
          {isYou ? (
            <span className="whitespace-nowrap text-fine text-slate"> {t.you}</span>
          ) : null}
        </p>
        {items.length > 0 ? (
          <RowMenu
            role={role}
            email={email}
            describedBy={emailId}
            items={items}
            busy={busy}
            muted={invited}
          />
        ) : (
          <span className="shrink-0 pe-1 text-fine text-slate">{role}</span>
        )}
      </div>
      {children}
    </li>
  );
}

function RowMenu({
  role,
  email,
  describedBy,
  items,
  busy,
  muted,
}: {
  role: string;
  email: string;
  describedBy: string;
  items: MenuItem[];
  busy: boolean;
  muted: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [focusIndex, setFocusIndex] = useState(0);
  const wrapRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const menuId = useId();

  useEffect(() => {
    if (open) itemRefs.current[focusIndex]?.focus();
  }, [open, focusIndex]);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  function openAt(index: number) {
    setFocusIndex(index);
    setOpen(true);
  }

  function close(returnFocus: boolean) {
    setOpen(false);
    if (returnFocus) triggerRef.current?.focus();
  }

  function onMenuKeyDown(event: React.KeyboardEvent) {
    const last = items.length - 1;
    const moves: Record<string, number> = {
      ArrowDown: focusIndex === last ? 0 : focusIndex + 1,
      ArrowUp: focusIndex === 0 ? last : focusIndex - 1,
      Home: 0,
      End: last,
    };
    if (event.key in moves) {
      event.preventDefault();
      setFocusIndex(moves[event.key]);
    } else if (event.key === "Escape") {
      event.preventDefault();
      close(true);
    } else if (event.key === "Tab") {
      setOpen(false);
    }
  }

  return (
    <div ref={wrapRef} className="relative shrink-0">
      <button
        ref={triggerRef}
        type="button"
        aria-busy={busy ? true : undefined}
        aria-describedby={describedBy}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          if (busy) return;
          if (open) close(false);
          else openAt(0);
        }}
        onKeyDown={(event) => {
          if (busy) return;
          if (event.key === "ArrowDown") {
            event.preventDefault();
            openAt(0);
          } else if (event.key === "ArrowUp") {
            event.preventDefault();
            openAt(items.length - 1);
          }
        }}
        className={`focus-ring -me-2 flex h-11 items-center gap-1 rounded-pill ps-3 pe-2 text-fine font-medium hover:bg-cloud motion-safe:transition-colors ${
          open ? "bg-cloud" : ""
        } ${muted ? "text-slate" : "text-charcoal"}`}
      >
        {role}
        {busy ? (
          <Spinner className="size-4" />
        ) : (
          <svg
            className={`size-4 motion-safe:transition-transform ${open ? "rotate-180" : ""}`}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M6 9l6 6 6-6" />
          </svg>
        )}
      </button>
      {open ? (
        <ul
          id={menuId}
          role="menu"
          aria-label={t.options(email)}
          onKeyDown={onMenuKeyDown}
          className="absolute end-0 top-full z-30 mt-1 min-w-48 rounded-tile bg-paper py-1.5 shadow-lift-lg"
        >
          {items.map((item, index) => (
            <li key={item.label} role="none">
              <button
                ref={(node) => {
                  itemRefs.current[index] = node;
                }}
                type="button"
                role="menuitem"
                tabIndex={index === focusIndex ? 0 : -1}
                onClick={() => {
                  close(true);
                  item.onSelect();
                }}
                className={`flex h-12 w-full items-center px-4 text-start text-copy outline-none hover:bg-cloud focus-visible:bg-cloud ${
                  item.danger ? "text-alert-ink" : "text-graphite"
                }`}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function Confirm({
  title,
  body,
  confirmLabel,
  pendingLabel,
  pending,
  onConfirm,
  onCancel,
}: {
  title: string;
  body: string;
  confirmLabel: string;
  pendingLabel: string;
  pending: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const panelRef = useRef<HTMLDivElement>(null);
  const titleId = useId();

  useEffect(() => {
    panelRef.current?.focus();
  }, []);

  return (
    <div
      ref={panelRef}
      role="group"
      aria-labelledby={titleId}
      tabIndex={-1}
      className="mb-2 mt-1 rounded-tile bg-cloud p-4 outline-none lg:p-5"
    >
      <h3 id={titleId} className="text-title font-medium text-graphite">
        {title}
      </h3>
      <p className="mt-2 text-copy text-charcoal">{body}</p>
      <div className="mt-5 flex flex-col items-center gap-2 lg:flex-row">
        <Button type="button" variant="danger" fit pending={pending} onClick={onConfirm}>
          {pending ? pendingLabel : confirmLabel}
        </Button>
        {pending ? null : (
          <button
            type="button"
            onClick={onCancel}
            className="focus-ring flex h-11 items-center rounded-pill px-5 text-copy font-medium text-brand-link hover:bg-brand-softer motion-safe:transition-colors"
          >
            {t.cancel}
          </button>
        )}
      </div>
    </div>
  );
}
