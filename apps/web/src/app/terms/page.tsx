import { LegalPage } from "@/components/legal/LegalPage";
import { copy } from "@/lib/copy";

export const metadata = {
  title: copy.privacy.termsTitle,
};

export default function TermsPage() {
  return <LegalPage page="terms" />;
}
