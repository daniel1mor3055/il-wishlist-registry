import { ThemeScope } from "@/components/ui/ThemeScope";

export default function EnterLayout({ children }: { children: React.ReactNode }) {
  return <ThemeScope theme="unset">{children}</ThemeScope>;
}
