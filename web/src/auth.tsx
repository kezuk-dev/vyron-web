import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api, type User } from "./api";

type Auth = {
  user: User | null;
  ready: boolean;
  login: (login: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    api<{ user: User }>("/api/auth/me")
      .then((r) => setUser(r.user))
      .catch(() => setUser(null))
      .finally(() => setReady(true));
    const lost = () => setUser(null);
    window.addEventListener("vyron:session-perdue", lost);
    return () => window.removeEventListener("vyron:session-perdue", lost);
  }, []);

  const login = useCallback(async (login: string, password: string) => {
    const r = await api<{ user: User }>("/api/auth/login", { body: { login, password } });
    setUser(r.user);
  }, []);

  const register = useCallback(async (username: string, email: string, password: string) => {
    const r = await api<{ user: User }>("/api/auth/register", { body: { username, email, password } });
    setUser(r.user);
  }, []);

  const logout = useCallback(async () => {
    await api("/api/auth/logout", { method: "POST" }).catch(() => undefined);
    setUser(null);
  }, []);

  const value = useMemo(() => ({ user, ready, login, register, logout }), [user, ready, login, register, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): Auth {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth hors de AuthProvider");
  return ctx;
}

/** Les pages réservées aux comptes : sans session, on passe par la connexion puis on revient. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <div className="page-loading" aria-busy="true" />;
  if (!user) return <Navigate to={`/connexion?suite=${encodeURIComponent(location.pathname)}`} replace />;
  return <>{children}</>;
}
