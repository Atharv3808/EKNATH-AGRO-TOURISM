import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Sprout, CalendarDays, ReceiptText, ChartNoAxesCombined } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { PrimaryButton } from "../components/ui";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/bookings");
    } catch (err) {
      setError((err as Error).message || "Invalid credentials");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] flex items-center justify-center p-4 sm:p-8">
      <div className="login-shell w-full max-w-5xl grid md:grid-cols-2 overflow-hidden ds-card">
        <section className="dashboard-hero login-brand hidden md:flex flex-col justify-between min-h-[520px]">
          <div className="flex items-center gap-3">
            <span className="brand-mark h-11 w-11 rounded-xl flex items-center justify-center"><Sprout size={24} /></span>
            <span className="hero-eyebrow">Eknath Agro Tourism</span>
          </div>
          <div className="space-y-4">
            <p className="hero-eyebrow">Business workspace</p>
            <h2 className="login-display text-4xl lg:text-5xl leading-tight">Welcome to your operations workspace.</h2>
            <p className="text-sm text-[#d6e7d8] max-w-sm">Manage reservations, GST billing and business reports in one place.</p>
          </div>
          <div className="flex gap-3 text-[#d5e5b3]" aria-hidden="true">
            {[CalendarDays, ReceiptText, ChartNoAxesCombined].map((Icon, index) => <span key={index} className="h-10 w-10 rounded-xl border border-white/25 flex items-center justify-center"><Icon size={19} /></span>)}
          </div>
        </section>
      <div className="w-full p-6 sm:p-10 flex flex-col justify-center">
        <div className="mb-6 flex items-center gap-3">
          <div className="h-11 w-11 rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)] flex items-center justify-center shrink-0">
            <Sprout className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Staff sign in</h1>
            <p className="text-xs text-[var(--text-secondary)] mt-0.5">
              Access Eknath Agro Tourism bookings and billing
            </p>
          </div>
        </div>

        {error && (
          <div role="alert" className="mb-4 rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-[var(--text-secondary)] mb-1.5">
              Email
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
              Password
            </label>
            <input
              type="password"
              aria-label="Password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              className="ds-input"
            />
          </div>
          <PrimaryButton type="submit" disabled={submitting} className="w-full">
            {submitting ? "Signing in..." : "Sign In"}
          </PrimaryButton>
        </form>
      </div>
      </div>
    </div>
  );
}
