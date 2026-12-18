import type { ReactNode } from "react";
import { CalendarDays, ChartNoAxesCombined, CreditCard, FileText, FolderOpen, Settings, Users, Wallet } from "lucide-react";

function sectionIcon(title: string) {
  const t = title.toLowerCase();
  if (t.includes("booking") || t.includes("calendar")) return CalendarDays;
  if (t.includes("invoice") || t.includes("billing")) return FileText;
  if (t.includes("customer") || t.includes("vendor")) return Users;
  if (t.includes("payment")) return CreditCard;
  if (t.includes("expense")) return Wallet;
  if (t.includes("report") || t.includes("dashboard")) return ChartNoAxesCombined;
  if (t.includes("setting")) return Settings;
  return FolderOpen;
}

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  featured?: boolean;
}

export function PageHeader({ title, subtitle, actions, featured = false }: PageHeaderProps) {
  const Icon = sectionIcon(title);
  return (
    <div className={featured ? "dashboard-hero flex flex-col xl:flex-row xl:items-center xl:justify-between gap-5" : "flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4"}>
      <div className={featured ? "" : "flex items-start gap-3.5 min-w-0"}>
        {!featured && <span className="section-icon shrink-0"><Icon size={22} strokeWidth={1.8} /></span>}
        <div className="min-w-0">
        {featured && <p className="hero-eyebrow mb-2">Eknath · Business workspace</p>}
        <h1 className={featured ? "text-3xl sm:text-4xl font-semibold tracking-tight" : "text-2xl sm:text-3xl font-semibold tracking-tight text-[var(--text-primary)]"}>{title}</h1>
        {subtitle && (
          <p className={featured ? "text-sm text-[#d6e7d8] mt-2 max-w-xl" : "text-sm text-[var(--text-secondary)] mt-1"}>{subtitle}</p>
        )}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
    </div>
  );
}
