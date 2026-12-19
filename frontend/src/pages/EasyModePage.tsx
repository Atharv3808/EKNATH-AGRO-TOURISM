import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  BedDouble,
  CreditCard,
  FileDown,
  FilePlus2,
  FileText,
  LogOut,
  TrendingUp,
  Users,
  LayoutDashboard,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch, downloadAuthenticatedFile, type DashboardSummary } from "../lib/api";

export function EasyModePage() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const isOwner = ["SUPER_ADMIN", "ADMIN", "MANAGER", "ACCOUNTANT"].includes(user?.role_code || "");

  const { data: dash } = useQuery({
    queryKey: ["dashboard-summary", "today"],
    queryFn: () => apiFetch<DashboardSummary>("/dashboard/summary/?range=today"),
    enabled: isOwner,
    retry: false,
  });

  const name = user?.first_name || user?.email?.split("@")[0] || "";

  const tiles = [
    {
      to: "/quick-bill",
      title: t("easy.newBill"),
      desc: t("easy.newBillDesc"),
      icon: FilePlus2,
      bg: "bg-[#17634F] text-white",
    },
    {
      to: "/bookings",
      title: t("easy.bookings"),
      desc: t("easy.bookingsDesc"),
      icon: BedDouble,
      bg: "bg-[#D97706] text-white",
    },
    {
      to: "/payments",
      title: t("easy.payments"),
      desc: t("easy.paymentsDesc"),
      icon: CreditCard,
      bg: "bg-[#1D4ED8] text-white",
    },
    {
      to: "/customers",
      title: t("easy.customers"),
      desc: t("easy.customersDesc"),
      icon: Users,
      bg: "bg-[#6D28D9] text-white",
    },
    {
      to: "/invoices",
      title: t("easy.pastBills"),
      desc: t("easy.pastBillsDesc"),
      icon: FileText,
      bg: "bg-[#475569] text-white",
    },
  ];

  const today = dash?.today_summary;

  return (
    <div className="space-y-6">
      <div className="dashboard-hero flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <p className="hero-eyebrow">{t("app.name")}</p>
          <h1 className="text-2xl sm:text-3xl font-bold text-white mt-1">
            {t("easy.greeting")}{name ? `, ${name}` : ""}!
          </h1>
          <p className="text-sm text-[#d6e7d8] mt-1">{t("easy.subtitle")}</p>
        </div>
        <Link
          to="/"
          className="inline-flex items-center justify-center gap-2 h-10 px-4 rounded-[var(--radius-pill)] bg-white/15 hover:bg-white/25 text-white text-xs font-semibold transition shrink-0"
        >
          <LayoutDashboard className="h-4 w-4" />
          {t("easy.switchFull")}
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className={isOwner ? "lg:col-span-2" : "lg:col-span-3"}>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
            {tiles.map((tile) => {
              const Icon = tile.icon;
              return (
                <Link
                  key={tile.to}
                  to={tile.to}
                  className={`${tile.bg} rounded-[24px] p-6 sm:p-7 flex flex-col items-center justify-center text-center gap-3 shadow-sm hover:brightness-105 active:scale-[0.98] transition min-h-[155px]`}
                >
                  <div className="h-14 w-14 rounded-2xl bg-white/20 flex items-center justify-center">
                    <Icon className="h-8 w-8" />
                  </div>
                  <div>
                    <p className="text-lg font-bold leading-tight">{tile.title}</p>
                    <p className="text-xs opacity-85 mt-1">{tile.desc}</p>
                  </div>
                </Link>
              );
            })}

            <button
              type="button"
              onClick={async () => {
                await logout();
                navigate("/login");
              }}
              className="bg-[#B91C1C] text-white rounded-[24px] p-6 sm:p-7 flex flex-col items-center justify-center text-center gap-3 shadow-sm hover:brightness-105 active:scale-[0.98] transition min-h-[155px]"
            >
              <div className="h-14 w-14 rounded-2xl bg-white/20 flex items-center justify-center">
                <LogOut className="h-8 w-8" />
              </div>
              <div>
                <p className="text-lg font-bold leading-tight">{t("app.signOut")}</p>
                <p className="text-xs opacity-85 mt-1">{t("app.name")}</p>
              </div>
            </button>
          </div>
        </div>

        {isOwner && (
          <aside className="ds-card p-6 space-y-4 h-fit">
            <div className="flex items-center gap-2.5 border-b border-[var(--border-subtle)] pb-3">
              <div className="h-9 w-9 rounded-xl bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center">
                <TrendingUp className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-base font-bold text-[var(--text-primary)]">{t("easy.ownerToday")}</h2>
                <p className="text-xs text-[var(--text-secondary)]">{today?.date || "—"}</p>
              </div>
            </div>

            <div className="space-y-2.5 text-sm">
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">{t("easy.todayBills")}</span>
                <span className="font-bold">₹{today?.invoiced_total || "0.00"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">{t("easy.cash")}</span>
                <span className="font-semibold text-[var(--accent-success)]">₹{today?.cash_collected || "0.00"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">{t("easy.upiBank")}</span>
                <span className="font-semibold text-[var(--accent-success)]">₹{today?.upi_bank_collected || "0.00"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--text-secondary)]">{t("easy.expenses")}</span>
                <span className="font-semibold text-red-700">₹{today?.expenses_total || "0.00"}</span>
              </div>
              <div className="flex justify-between border-t border-[var(--border-subtle)] pt-3 text-base font-bold">
                <span>{t("easy.profit")}</span>
                <span className="text-[var(--accent-primary)]">₹{today?.estimated_profit || "0.00"}</span>
              </div>
            </div>

            <button
              type="button"
              onClick={() =>
                void downloadAuthenticatedFile(
                  "/reports/export/?type=gst&export_format=xlsx&range=month",
                  "eknath_gst_ca_report.xlsx"
                )
              }
              className="w-full h-11 rounded-[var(--radius-pill)] bg-[#1D4ED8] text-white text-sm font-bold inline-flex items-center justify-center gap-2 hover:brightness-105 transition"
            >
              <FileDown className="h-4 w-4" />
              {t("easy.gstExcel")}
            </button>
          </aside>
        )}
      </div>
    </div>
  );
}
