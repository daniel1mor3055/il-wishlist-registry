"use client";

import { useState, useTransition } from "react";
import { patchRegistry } from "@/app/editor/actions";
import { CoverEditor } from "@/components/editor/CoverEditor";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { SavedStatus } from "@/components/ui/SavedStatus";
import { copy } from "@/lib/copy";
import type { Cover } from "@/lib/types";

const cloudField =
  "focus-ring mt-1.5 w-full resize-none rounded-tile bg-cloud px-4 py-3 text-copy text-graphite outline-none placeholder:text-placeholder focus:bg-paper";

export function StoryForm({
  story,
  cover,
  slug,
  coupleNames,
}: {
  story: string;
  cover: Cover;
  slug: string;
  coupleNames: string;
}) {
  const [storyText, setStory] = useState(story);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();

  function save() {
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await patchRegistry({ story: storyText.trim() });
      if (result.ok) setSaved(true);
      else setError(result.error);
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <CoverEditor slug={slug} coupleNames={coupleNames} cover={cover} />
      <div className="rounded-sheet bg-paper shadow-lift-md">
        <div className="px-5 pb-6 pt-5 lg:px-8 lg:pt-8">
          <p className="text-copy text-charcoal lg:text-lead">{copy.editor.story.body}</p>
          <label className="mt-6 block text-start">
            <span className="block text-fine font-medium text-slate">
              {copy.editor.story.storyLabel}
            </span>
            <textarea
              value={storyText}
              onChange={(event) => setStory(event.target.value)}
              placeholder={copy.editor.story.storyPlaceholder}
              maxLength={2000}
              rows={4}
              className={cloudField}
            />
          </label>
        </div>
        <div className="mt-auto border-t border-hairline px-5 pb-5 pt-4 lg:px-8 lg:pb-6">
          {error ? <Alert>{error}</Alert> : null}
          <div className="flex flex-col items-center gap-3 lg:flex-row">
            <Button type="button" onClick={save} pending={pending} fit>
              {pending ? copy.editor.story.saving : copy.editor.story.save}
            </Button>
            {saved ? <SavedStatus>{copy.editor.story.saved}</SavedStatus> : null}
          </div>
        </div>
      </div>
    </div>
  );
}
