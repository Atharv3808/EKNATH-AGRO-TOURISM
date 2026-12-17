import type { ButtonHTMLAttributes, ReactNode } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  children: ReactNode;
  size?: "sm" | "md" | "lg";
}

const SIZE_CLASSES = {
  sm: "h-8 px-3.5 text-xs",
  md: "h-10 px-5 text-sm",
  lg: "h-11 px-6 text-sm",
};

export function PrimaryButton({
  children,
  className = "",
  size = "md",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-[var(--radius-pill)] bg-[var(--accent-primary)] text-white font-semibold transition-all duration-150 hover:brightness-95 active:scale-[0.99] focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]/40 disabled:opacity-50 disabled:pointer-events-none ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({
  children,
  className = "",
  size = "md",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-[var(--radius-pill)] bg-[var(--bg-surface)] border border-[var(--border-subtle)] text-[var(--text-primary)] font-medium transition-all duration-150 hover:bg-[var(--bg-canvas)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]/25 disabled:opacity-50 disabled:pointer-events-none ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
