import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Sprout, CalendarDays, ReceiptText, ChartNoAxesCombined, Delete, KeyRound, Mail } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { PrimaryButton } from "../components/ui";

interface PinUser {
  id: number;
  display_name: string;
  role_code: string | null;
  role_name: string;
}

export function LoginPage() {
  const { t } = useTranslation();
  const { login, pinLogin, isAuthenticated, isLoading } = useAuth();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const destination = from?.startsWith("/") && !from.startsWith("//") && !from.startsWith("/login") ? from : "/";
  const navigate = useNavigate();

  const [mode, setMode] = useState<"password" | "pin">("password");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [selectedPinUser, setSelectedPinUser] = useState<number | null>(null);
  const [pin, setPin] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: pinUsers } = useQuery({
    queryKey: ["pin-users"],
    queryFn: () => apiFetch<PinUser[]>("/auth/pin-users/"),
    enabled: mode === "pin",
    retry: false,
  });

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate(destination, { replace: true });
    } catch (err) {
      setError((err as Error).message || "Invalid credentials");
    } finally {
      setSubmitting(false);
    }
  };

  const handlePinDigit = async (digit: string) => {
    if (!selectedPinUser || submitting || pin.length >= 4) return;
    const next = pin + digit;
    setPin(next);
    setError("");
    if (next.length === 4) {
      setSubmitting(true);
      try {
        await pinLogin(selectedPinUser, next);
        navigate(destination === "/" ? "/easy" : destination, { replace: true });
      } catch (err) {
        setError((err as Error).message || "Invalid PIN");
        setPin("");
      } finally {
        setSubmitting(false);
      }
    }
  };

  if (isLoading) return <div role="status">{t("app.checkingSession")}</div>;
  if (isAuthenticated) return <Navigate to={destination} replace />;

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] flex flex-col items-center justify-center p-4 sm:p-8 gap-4">
      <div className="w-full max-w-5xl flex justify-end">
        <LanguageSwitcher />
      </div>
      <div className="login-shell w-full max-w-5xl grid md:grid-cols-2 overflow-hidden ds-card">
        <section className="dashboard-hero login-brand hidden md:flex flex-col justify-between min-h-[520px]">
          <div className="flex items-center gap-3">
            <span className="brand-mark h-11 w-11 rounded-xl flex items-center justify-center"><Sprout size={24} /></span>
            <span className="hero-eyebrow">{t("app.name")}</span>
          </div>
          <div className="space-y-4">
            <p className="hero-eyebrow">{t("app.workspace")}</p>
            <h2 className="login-display text-4xl lg:text-5xl leading-tight">{t("auth.heroTitle")}</h2>
            <p className="text-sm text-[#d6e7d8] max-w-sm">{t("auth.heroDesc")}</p>
          </div>
          <div className="flex gap-3 text-[#d5e5b3]" aria-hidden="true">
            {[CalendarDays, ReceiptText, ChartNoAxesCombined].map((Icon, index) => (
              <span key={index} className="h-10 w-10 rounded-xl border border-white/25 flex items-center justify-center">
                <Icon size={19} />
              </span>
            ))}
          </div>
        </section>

        <div className="w-full p-6 sm:p-10 flex flex-col justify-center">
          <div className="mb-5 flex items-center gap-3">
            <div className="h-11 w-11 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center shrink-0">
              <Sprout className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">{t("auth.title")}</h1>
              <p className="text-xs text-[var(--text-secondary)] mt-0.5">{t("auth.subtitle")}</p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-1.5 rounded-[var(--radius-pill)] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-1 mb-5">
            <button
              type="button"
              onClick={() => { setMode("password"); setError(""); }}
              className={`h-9 rounded-[var(--radius-pill)] text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition ${
                mode === "password" ? "bg-[var(--accent-primary)] text-white" : "text-[var(--text-secondary)]"
              }`}
            >
              <Mail className="h-3.5 w-3.5" /> {t("auth.tabPassword")}
            </button>
            <button
              type="button"
              onClick={() => { setMode("pin"); setError(""); setPin(""); }}
              className={`h-9 rounded-[var(--radius-pill)] text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition ${
                mode === "pin" ? "bg-[var(--accent-primary)] text-white" : "text-[var(--text-secondary)]"
              }`}
            >
              <KeyRound className="h-3.5 w-3.5" /> {t("auth.tabPin")}
            </button>
          </div>

          {error && (
            <div role="alert" className="mb-4 rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
              {error}
            </div>
          )}

          {mode === "password" ? (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
                  {t("auth.email")}
                </label>
                <input
                  type="email"
                  aria-label="Email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="staff@eknathagro.in"
                  className="ds-input"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
                  {t("auth.password")}
                </label>
                <input
                  type="password"
                  aria-label="Password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="ds-input"
                />
              </div>
              <PrimaryButton type="submit" disabled={submitting} className="w-full">
                {submitting ? t("auth.signingIn") : t("auth.signIn")}
              </PrimaryButton>
            </form>
          ) : (
            <div className="space-y-4">
              {!pinUsers || pinUsers.length === 0 ? (
                <p className="text-xs text-[var(--text-secondary)] rounded-xl bg-[var(--bg-canvas)] p-4 border border-[var(--border-subtle)]">
                  {t("auth.noPinUsers")}
                </p>
              ) : (
                <>
                  <div className="space-y-2">
                    <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("auth.selectStaff")}</p>
                    <div className="grid grid-cols-2 gap-2">
                      {pinUsers.map((u) => (
                        <button
                          key={u.id}
                          type="button"
                          onClick={() => { setSelectedPinUser(u.id); setPin(""); setError(""); }}
                          className={`rounded-2xl border p-3 text-left transition ${
                            selectedPinUser === u.id
                              ? "border-[var(--accent-primary)] bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                              : "border-[var(--border-subtle)] bg-[var(--bg-surface)] hover:bg-[var(--bg-canvas)]"
                          }`}
                        >
                          <p className="text-sm font-bold truncate">{u.display_name}</p>
                          <p className="text-[11px] opacity-75 truncate">{u.role_name}</p>
                        </button>
                      ))}
                    </div>
                  </div>

                  {selectedPinUser && (
                    <div className="space-y-3">
                      <p className="text-xs font-semibold text-center text-[var(--text-secondary)]">{t("auth.enterPin")}</p>
                      <div className="flex justify-center gap-3">
                        {[0, 1, 2, 3].map((idx) => (
                          <span
                            key={idx}
                            className={`h-4 w-4 rounded-full border-2 transition ${
                              pin.length > idx
                                ? "bg-[var(--accent-primary)] border-[var(--accent-primary)]"
                                : "border-[var(--border-subtle)]"
                            }`}
                          />
                        ))}
                      </div>
                      <div className="grid grid-cols-3 gap-2 max-w-[260px] mx-auto">
                        {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((d) => (
                          <button
                            key={d}
                            type="button"
                            disabled={submitting}
                            onClick={() => void handlePinDigit(d)}
                            className="h-12 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-lg font-bold text-[var(--text-primary)] hover:bg-[var(--accent-soft)] active:scale-95 transition"
                          >
                            {d}
                          </button>
                        ))}
                        <button
                          type="button"
                          onClick={() => setPin("")}
                          className="h-12 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] text-xs font-semibold text-[var(--text-secondary)]"
                        >
                          {t("auth.clear")}
                        </button>
                        <button
                          type="button"
                          disabled={submitting}
                          onClick={() => void handlePinDigit("0")}
                          className="h-12 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-lg font-bold text-[var(--text-primary)] hover:bg-[var(--accent-soft)] active:scale-95 transition"
                        >
                          0
                        </button>
                        <button
                          type="button"
                          onClick={() => setPin((p) => p.slice(0, -1))}
                          aria-label="Backspace"
                          className="h-12 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-canvas)] flex items-center justify-center text-[var(--text-secondary)]"
                        >
                          <Delete className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
