"use client";

import { RegistryShell } from "@/components/registry/RegistryShell";
import { Button } from "@/components/ui/Button";
import { ThemeScope } from "@/components/ui/ThemeScope";
import { copy } from "@/lib/copy";

/** G10. The API failed, so say so: not-found would send the guest to retype a good link. */
export default function RegistryError({ retry }: { error: Error; retry: () => void }) {
  return (
    <ThemeScope theme="unset">
      <RegistryShell message={copy.errors.guest} messageAs="h1">
        <p className="mt-2 text-copy text-slate">{copy.errors.guestHint}</p>
        <div className="mt-6">
          <Button type="button" onClick={() => retry()}>
            {copy.errors.retry}
          </Button>
        </div>
      </RegistryShell>
    </ThemeScope>
  );
}
