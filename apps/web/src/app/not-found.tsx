import { RegistryShell } from "@/components/registry/RegistryShell";
import { Button } from "@/components/ui/Button";
import { ThemeScope } from "@/components/ui/ThemeScope";
import { copy } from "@/lib/copy";

export default function NotFound() {
  return (
    <ThemeScope theme="unset">
      <RegistryShell message={copy.errors.notFound} messageAs="h1" mark="lock">
        <div className="mt-6">
          <Button href="/">{copy.errors.home}</Button>
        </div>
      </RegistryShell>
    </ThemeScope>
  );
}
