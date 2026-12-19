import { useMemo, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  BarChart3,
  Bell,
  Sprout,
  CalendarDays,
  ChevronRight,
  CreditCard,
  FilePlus2,
  FileText,
  LayoutDashboard,
  LayoutGrid,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Receipt,
  Search,
  Settings,
  Tags,
  Truck,
  Users,
  X,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { type LucideIcon } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch, type InvoiceTemplateConfig } from "../lib/api";
import { LanguageSwitcher } from "./LanguageSwitcher";

const navGroups: {
  titleKey: string;
  ownerOnly?: boolean;
  items: { to: string; labelKey: string; icon: LucideIcon; end?: boolean; ownerOnly?: boolean }[];
}[] = [
  {
    titleKey: "nav.overview",
    items: [
      { to: "/easy", labelKey: "nav.easyMode", icon: LayoutGrid },
      { to: "/quick-bill", labelKey: "nav.quickBill", icon: FilePlus2 },
      { to: "/", labelKey: "nav.dashboard", icon: LayoutDashboard, end: true },
    ],
  },
  {
    titleKey: "nav.operations",
    items: [
      { to: "/bookings", labelKey: "nav.bookings", icon: CalendarDays },
      { to: "/customers", labelKey: "nav.customers", icon: Users },
      { to: "/services", labelKey: "nav.services", icon: Tags, ownerOnly: true },
    ],
  },
  {
    titleKey: "nav.financeGst",
    items: [
      { to: "/invoices", labelKey: "nav.invoices", icon: FileText },
      { to: "/payments", labelKey: "nav.payments", icon: CreditCard },
      { to: "/expenses", labelKey: "nav.expenses", icon: Receipt, ownerOnly: true },
      { to: "/vendors", labelKey: "nav.vendors", icon: Truck, ownerOnly: true },
      { to: "/reports", labelKey: "nav.reports", icon: BarChart3, ownerOnly: true },
    ],
  },
  {
    titleKey: "nav.system",
    ownerOnly: true,
    items: [
      { to: "/settings", labelKey: "nav.settings", icon: Settings, ownerOnly: true },
    ],
  },
];

const allNavItems = navGroups.flatMap((g) => g.items);

const ROUTE_META: { match: (path: string) => boolean; title: string; crumbs: { label: string; to?: string }[] }[] = [
  { match: (p) => p === "/", title: "Dashboard", crumbs: [{ label: "Overview" }] },
  { match: (p) => p === "/invoices", title: "Billing & Invoices", crumbs: [{ label: "Billing & Invoices" }] },
  {
    match: (p) => p === "/invoices/new",
    title: "New Tax Invoice",
    crumbs: [{ label: "Billing & Invoices", to: "/invoices" }, { label: "New Tax Invoice" }],
  },
  {
    match: (p) => /^\/invoices\/\d+/.test(p),
    title: "Invoice Details",
    crumbs: [{ label: "Billing & Invoices", to: "/invoices" }, { label: "Invoice Details" }],
  },
  { match: (p) => p === "/bookings", title: "Bookings", crumbs: [{ label: "Bookings" }] },
  {
    match: (p) => p === "/bookings/new",
    title: "New Booking",
    crumbs: [{ label: "Bookings", to: "/bookings" }, { label: "New Booking" }],
  },
  {
    match: (p) => p === "/bookings/calendar",
    title: "Booking Calendar",
    crumbs: [{ label: "Bookings", to: "/bookings" }, { label: "Calendar" }],
  },
  {
    match: (p) => p === "/bookings/availability",
    title: "Resource Availability",
    crumbs: [{ label: "Bookings", to: "/bookings" }, { label: "Availability" }],
  },
  {
    match: (p) => /^\/bookings\/\d+\/edit/.test(p),
    title: "Edit Booking",
    crumbs: [{ label: "Bookings", to: "/bookings" }, { label: "Edit" }],
  },
  {
    match: (p) => /^\/bookings\/\d+/.test(p),
    title: "Booking Details",
    crumbs: [{ label: "Bookings", to: "/bookings" }, { label: "Details" }],
  },
  { match: (p) => p === "/customers", title: "Customers", crumbs: [{ label: "Customers" }] },
  { match: (p) => p === "/services", title: "Service Categories", crumbs: [{ label: "Services" }] },
  { match: (p) => p === "/payments", title: "Payments", crumbs: [{ label: "Payments" }] },
  { match: (p) => p === "/expenses", title: "Expenses", crumbs: [{ label: "Expenses" }] },
  { match: (p) => p === "/vendors", title: "Vendors", crumbs: [{ label: "Vendors" }] },
  { match: (p) => p === "/reports", title: "Reports", crumbs: [{ label: "Reports" }] },
  { match: (p) => p === "/settings", title: "Settings", crumbs: [{ label: "Settings" }] },
];

export function Layout() {
  const { t } = useTranslation();
  const { user, isAuthenticated, logout } = useAuth();
  const isOwner = !user?.role_code || ["SUPER_ADMIN", "ADMIN", "MANAGER", "ACCOUNTANT"].includes(user.role_code);
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [quickJump, setQuickJump] = useState("");

  const { data: templateCfg } = useQuery({
    queryKey: ["invoice-template-config"],
    queryFn: () => apiFetch<InvoiceTemplateConfig>("/invoice-template/"),
    retry: false,
    enabled: isAuthenticated,
  });

  const routeInfo = useMemo<{
    title: string;
    crumbs: { label: string; to?: string }[];
  }>(() => {
    return (
      ROUTE_META.find((r) => r.match(location.pathname)) || {
        title: "Eknath Agro Tourism",
        crumbs: [{ label: "Workspace" }],
      }
    );
  }, [location.pathname]);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const visibleNavGroups = useMemo(
    () =>
      navGroups
        .filter((g) => !g.ownerOnly || isOwner)
        .map((g) => ({
          ...g,
          items: g.items.filter((i) => !i.ownerOnly || isOwner),
        }))
        .filter((g) => g.items.length > 0),
    [isOwner]
  );

  const handleQuickJump = (e: React.FormEvent) => {
    e.preventDefault();
    const q = quickJump.trim().toLowerCase();
    if (!q) return;
    const match = allNavItems.find((item) => t(item.labelKey).toLowerCase().includes(q));
    if (match) {
      navigate(match.to);
      setQuickJump("");
    }
  };

  const userInitials = user
    ? (user.first_name?.[0] || user.email?.[0] || "U").toUpperCase()
    : "G";

  const SidebarContent = ({ isMobile = false }: { isMobile?: boolean }) => {
    const isCollapsed = !isMobile && collapsed;
    return (
      <div className="sidebar-inner flex flex-col h-full">
        {/* Brand Header */}
        <div
          className={`sidebar-brand h-20 px-4 border-b border-[var(--border-subtle)] flex items-center ${
            isCollapsed ? "justify-center" : "justify-between"
          }`}
        >
          <Link
            to="/"
            onClick={() => isMobile && setMobileOpen(false)}
            className="flex items-center gap-3 min-w-0"
          >
            {templateCfg?.logo_url ? (
              <img
                src={templateCfg.logo_url}
                alt="Eknath Agro Tourism"
                className="h-9 w-9 rounded-xl object-contain border border-[var(--border-subtle)] bg-white p-0.5 shrink-0"
              />
            ) : (
              <div className="brand-mark h-10 w-10 rounded-xl flex items-center justify-center shrink-0">
                <Sprout className="h-5 w-5" />
              </div>
            )}
            {!isCollapsed && (
              <div className="min-w-0">
                <h1 className="text-sm font-bold leading-tight text-[#f2f7ed] truncate">
                  {t("app.name")}
                </h1>
                <p className="sidebar-muted text-[11px] truncate">
                  {t("app.subtitle")}
                </p>
              </div>
            )}
          </Link>
          {isMobile && (
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="h-8 w-8 rounded-full flex items-center justify-center text-[var(--text-secondary)] hover:bg-[var(--bg-canvas)]"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-3 space-y-4 overflow-y-auto">
          {visibleNavGroups.map((group) => (
            <div key={group.titleKey} className="space-y-1">
              {!isCollapsed && (
                <p className="sidebar-muted px-3.5 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em]">
                  {t(group.titleKey)}
                </p>
              )}
              {group.items.map((item) => {
                const Icon = item.icon;
                const label = t(item.labelKey);
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    title={isCollapsed ? label : undefined}
                    onClick={() => isMobile && setMobileOpen(false)}
                    className={({ isActive }) =>
                      `sidebar-link group relative flex items-center ${
                        isCollapsed ? "justify-center px-0" : "gap-3 px-3.5"
                      } h-10 rounded-[var(--radius-pill)] text-sm font-medium transition-colors ${
                        isActive
                          ? "bg-[var(--accent-soft)] text-[var(--accent-primary)] font-semibold"
                          : "text-[var(--text-secondary)] hover:bg-[var(--bg-canvas)] hover:text-[var(--text-primary)]"
                      }`
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive
                              ? "text-[var(--accent-primary)]"
                              : "text-[var(--text-secondary)] group-hover:text-[var(--text-primary)]"
                          }`}
                        />
                        {!isCollapsed && <span className="truncate">{label}</span>}
                        {isCollapsed && (
                          <span className="pointer-events-none absolute left-full ml-3 z-50 whitespace-nowrap rounded-lg bg-[var(--text-primary)] px-2.5 py-1 text-xs font-medium text-white opacity-0 shadow-md transition-opacity group-hover:opacity-100">
                            {label}
                          </span>
                        )}
                      </>
                    )}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        {/* Footer / Collapse & Auth */}
        <div className="sidebar-footer p-3 border-t space-y-2">
          {!isMobile && (
            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              className={`w-full flex items-center ${
                isCollapsed ? "justify-center" : "gap-3 px-3.5"
              } sidebar-muted h-9 rounded-[var(--radius-pill)] text-xs font-medium transition`}
              title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {isCollapsed ? (
                <PanelLeftOpen className="h-4 w-4 shrink-0" />
              ) : (
                <>
                  <PanelLeftClose className="h-4 w-4 shrink-0" />
                  <span>{t("app.collapseSidebar")}</span>
                </>
              )}
            </button>
          )}

          {isAuthenticated && user ? (
            <button
              type="button"
              onClick={handleLogout}
              title={isCollapsed ? t("app.signOut") : undefined}
              className={`w-full flex items-center ${
                isCollapsed ? "justify-center" : "gap-3 px-3.5"
              } sidebar-link h-9 rounded-[var(--radius-pill)] border border-[#ffffff30] text-xs font-medium transition`}
            >
              <LogOut className="h-3.5 w-3.5 shrink-0" />
              {!isCollapsed && <span>{t("app.signOut")}</span>}
            </button>
          ) : (
            <NavLink
              to="/login"
              onClick={() => isMobile && setMobileOpen(false)}
              className={`flex items-center justify-center h-9 rounded-[var(--radius-pill)] bg-[var(--accent-primary)] text-white text-xs font-semibold hover:brightness-95 transition ${
                isCollapsed ? "px-2" : "px-4"
              }`}
            >
              {isCollapsed ? "In" : t("app.staffLogin")}
            </NavLink>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="h-screen overflow-hidden bg-[var(--bg-canvas)] flex print:h-auto print:overflow-visible print:bg-white">
      {/* Desktop Sidebar */}
      <aside
        className={`workspace-sidebar hidden md:block shrink-0 border-r transition-all duration-200 h-full print:hidden ${
          collapsed ? "w-20" : "w-64"
        }`}
      >
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-black/35"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="workspace-sidebar relative w-72 max-w-[85vw] h-full border-r border-[var(--border-subtle)] shadow-xl z-10">
            <SidebarContent isMobile />
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 min-w-0 flex flex-col h-full overflow-hidden print:h-auto print:overflow-visible">
        {/* Top Header */}
        <header className="workspace-header h-16 shrink-0 border-b border-[var(--border-subtle)] px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4 z-30 print:hidden">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="md:hidden h-9 w-9 rounded-full border border-[var(--border-subtle)] flex items-center justify-center text-[var(--text-primary)] hover:bg-[var(--bg-canvas)]"
            >
              <Menu className="h-4 w-4" />
            </button>

            <div className="min-w-0">
              <nav
                aria-label="Breadcrumb"
                className="flex items-center gap-1 text-[11px] text-[var(--text-secondary)]"
              >
                <Link to="/" className="hover:text-[var(--text-primary)] transition">
                  Home
                </Link>
                {routeInfo.crumbs.map((c, idx) => (
                  <span key={idx} className="flex items-center gap-1 min-w-0">
                    <ChevronRight className="h-3 w-3 shrink-0" />
                    {c.to ? (
                      <Link to={c.to} className="hover:text-[var(--text-primary)] truncate">
                        {c.label}
                      </Link>
                    ) : (
                      <span className="text-[var(--text-primary)] font-medium truncate">
                        {c.label}
                      </span>
                    )}
                  </span>
                ))}
              </nav>
              <p className="text-sm font-semibold text-[var(--text-primary)] truncate">
                {routeInfo.title}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <LanguageSwitcher />
            {/* Quick Navigation Search */}
            <form onSubmit={handleQuickJump} className="hidden xl:block relative w-52">
              <Search className="h-3.5 w-3.5 text-[var(--text-secondary)] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={quickJump}
                onChange={(e) => setQuickJump(e.target.value)}
                aria-label="Jump to page" placeholder={t("app.jumpToPage")}
                className="w-full h-9 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-canvas)]/70 pl-8 pr-3 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-secondary)] focus:bg-[var(--bg-surface)] focus:border-[var(--accent-primary)] focus:outline-none transition"
              />
            </form>

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                aria-label="Notifications"
                className="h-9 w-9 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] flex items-center justify-center text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-canvas)] transition"
              >
                <Bell className="h-4 w-4" />
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-72 ds-card shadow-lg p-4 z-40">
                  <div className="flex items-center justify-between pb-2 border-b border-[var(--border-subtle)]">
                    <span className="text-xs font-semibold text-[var(--text-primary)]">
                      Notifications
                    </span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                    >
                      Close
                    </button>
                  </div>
                  <p className="text-xs text-[var(--text-secondary)] py-4 text-center">
                    You&apos;re all caught up. No new alerts.
                  </p>
                </div>
              )}
            </div>

            {/* User Profile */}
            <div className="flex items-center gap-2.5 pl-2 border-l border-[var(--border-subtle)]">
              <div className="h-9 w-9 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] text-xs font-bold flex items-center justify-center shrink-0">
                {userInitials}
              </div>
              <div className="hidden sm:block text-left min-w-0 max-w-[150px]">
                <p className="text-xs font-semibold text-[var(--text-primary)] truncate">
                  {isAuthenticated && user ? user.email : "Guest Session"}
                </p>
                <p className="text-[11px] text-[var(--text-secondary)] truncate">
                  {isAuthenticated && user
                    ? user.role_name || user.role_code || "Staff"
                    : "Not signed in"}
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* Main Content */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto overflow-x-hidden print:p-0 print:overflow-visible">
          <div className="max-w-7xl mx-auto">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
