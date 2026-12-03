"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { patchRegistry } from "@/app/editor/actions";
import { EditorFrame } from "@/components/editor/EditorFrame";
import { C11DueCalendar } from "@/components/illustrations/C11DueCalendar";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { DatePicker } from "@/components/ui/DatePicker";
import { SavedStatus } from "@/components/ui/SavedStatus";
import { copy } from "@/lib/copy";

export function DueDateForm({
  coupleNames,
  dueDate: initialDueDate,
}: {
  coupleNames: string;
  dueDate: string | null;
}) {
  const [dueDate, setDueDate] = useState(initialDueDate ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();
  const router = useRouter();

  function save() {
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await patchRegistry({ dueDate: dueDate || null });
      if (result.ok) {
        setSaved(true);
        router.refresh();
      } else setError(result.error);
    });
  }

  return (
    <EditorFrame
      title={copy.editor.dueDate.title}
      lead={coupleNames}
      back="/editor/settings"
    >
      <div className="overflow-hidden rounded-sheet bg-paper shadow-lift-md lg:grid lg:grid-cols-[320px_minmax(0,1fr)]">
        <C11DueCalendar />
        <div className="flex min-w-0 flex-col">
          <div className="px-5 pb-7 pt-6 lg:flex lg:flex-1 lg:items-center lg:px-8 lg:py-10">
            <div className="w-full">
              <DatePicker
                label={copy.editor.wizard.dueDateLabel}
                name="dueDate"
                value={dueDate}
                onChange={setDueDate}
              />
            </div>
          </div>
          <div className="mt-auto border-t border-hairline px-5 pb-5 pt-4 lg:px-8 lg:pb-6">
            {error ? <Alert>{error}</Alert> : null}
            <div className="flex flex-col items-center gap-3 lg:flex-row">
              <Button type="button" onClick={save} pending={pending} fit>
                {pending ? copy.editor.dueDate.saving : copy.editor.dueDate.save}
              </Button>
              {saved ? <SavedStatus>{copy.editor.dueDate.saved}</SavedStatus> : null}
            </div>
          </div>
        </div>
      </div>
    </EditorFrame>
  );
}
