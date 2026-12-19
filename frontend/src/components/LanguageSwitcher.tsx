import { useTranslation } from "react-i18next";
import { Languages } from "lucide-react";
import { setAppLanguage } from "../i18n";

export function LanguageSwitcher({ className = "" }: { className?: string }) {
  const { i18n } = useTranslation();
  const isMr = i18n.language === "mr";

  return (
    <div
      role="group"
      aria-label="Language switcher"
      className={`inline-flex items-center rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0.5 text-xs font-semibold ${className}`}
    >
      <Languages className="h-3.5 w-3.5 mx-1.5 text-[var(--accent-primary)] shrink-0" aria-hidden="true" />
      <button
        type="button"
        onClick={() => setAppLanguage("en")}
        className={`px-2.5 py-1 rounded-[var(--radius-pill)] transition ${
          !isMr
            ? "bg-[var(--accent-primary)] text-white"
            : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
        }`}
      >
        EN
      </button>
      <button
        type="button"
        onClick={() => setAppLanguage("mr")}
        className={`px-2.5 py-1 rounded-[var(--radius-pill)] transition ${
          isMr
            ? "bg-[var(--accent-primary)] text-white"
            : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
        }`}
      >
        मराठी
      </button>
    </div>
  );
}
