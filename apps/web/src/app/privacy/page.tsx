import { LegalPage } from "@/components/legal/LegalPage";
import { copy } from "@/lib/copy";

export const metadata = {
  title: copy.privacy.title,
};

export default function PrivacyPage() {
  return <LegalPage page="privacy" />;
}
