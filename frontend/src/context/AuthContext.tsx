import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiFetch, clearAuthStorage, type AuthUser } from "../lib/api";

interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  pinLogin: (userId: number, pin: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(() =>
    Boolean(localStorage.getItem("access_token") || localStorage.getItem("refresh_token"))
  );

  useEffect(() => {
    let active = true;
    const onExpired = () => {
      setUser(null);
      setIsLoading(false);
      queryClient.clear();
    };
    let sessionVersion = 0;
    const onStorage = (event: StorageEvent) => {
      if (event.key !== "access_token" && event.key !== null) return;
      const version = ++sessionVersion;
      setUser(null);
      queryClient.clear();
      const token = localStorage.getItem("access_token");
      if (!token) {
        setIsLoading(false);
        return;
      }
      setIsLoading(true);
      apiFetch<AuthUser>("/auth/me/").then((profile) => {
        if (active && version === sessionVersion) setUser(profile);
      }).catch(() => {
        if (active && version === sessionVersion) clearAuthStorage();
      }).finally(() => {
        if (active && version === sessionVersion) setIsLoading(false);
      });
    };
    window.addEventListener("auth:expired", onExpired);
    window.addEventListener("storage", onStorage);
    const hasToken = localStorage.getItem("access_token") || localStorage.getItem("refresh_token");
    if (hasToken) {
      apiFetch<AuthUser>("/auth/me/").then((profile) => {
        if (!active) return;
        localStorage.setItem("auth_user", JSON.stringify(profile));
        setUser(profile);
      }).catch(() => {
        if (active) clearAuthStorage();
      }).finally(() => {
        if (active) setIsLoading(false);
      });
    } else {
      setIsLoading(false);
    }
    return () => {
      active = false;
      window.removeEventListener("auth:expired", onExpired);
      window.removeEventListener("storage", onStorage);
    };
  }, [queryClient]);

  const login = async (email: string, password: string) => {
    const res = await apiFetch<{ access: string; refresh: string; user: AuthUser }>(
      "/auth/login/", { method: "POST", body: JSON.stringify({ email, password }) }
    );
    queryClient.clear();
    localStorage.setItem("access_token", res.access);
    localStorage.setItem("refresh_token", res.refresh);
    localStorage.setItem("auth_user", JSON.stringify(res.user));
    setUser(res.user);
  };

  const pinLogin = async (userId: number, pin: string) => {
    const res = await apiFetch<{ access: string; refresh: string; user: AuthUser }>(
      "/auth/pin-login/", { method: "POST", body: JSON.stringify({ user_id: userId, pin }) }
    );
    queryClient.clear();
    localStorage.setItem("access_token", res.access);
    localStorage.setItem("refresh_token", res.refresh);
    localStorage.setItem("auth_user", JSON.stringify(res.user));
    setUser(res.user);
  };

  const logout = async () => {
    const refresh = localStorage.getItem("refresh_token");
    const request = refresh ? apiFetch("/auth/logout/", {
      method: "POST", body: JSON.stringify({ refresh }),
    }).catch(() => undefined) : Promise.resolve();
    clearAuthStorage();
    setUser(null);
    queryClient.clear();
    await request;
  };

  return (
    <AuthContext.Provider value={{ user, isAuthenticated: Boolean(user), isLoading, login, pinLogin, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
