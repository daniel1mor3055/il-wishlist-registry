"use client";

import { EditorFrame } from "@/components/editor/EditorFrame";
import { Button } from "@/components/ui/Button";
import { ThemeScope } from "@/components/ui/ThemeScope";
import { copy } from "@/lib/copy";

export default function EditorError({ retry }: { error: Error; retry: () => void }) {
  return (
    <ThemeScope theme="unset" className="min-h-dvh">
      <EditorFrame title={copy.errors.title} lead={copy.errors.editorLead} narrow>
        <Button type="button" onClick={() => retry()} fit>
          {copy.errors.retry}
        </Button>
      </EditorFrame>
    </ThemeScope>
  );
}
