// Les appels à l'API Vyron (même origine : le cookie de session part tout seul).

export type User = { id: number; username: string; email: string; created_at: number };

export type ServerSummary = {
  id: number;
  name: string;
  key_prefix: string;
  created_at: number;
  last_seen: number | null;
  online: boolean;
  motd: string | null;
  players: number;
  max: number | null;
  version: string | null;
};

export type Player = { id: number; name: string; x?: number; y?: number; z?: number; heading?: number; vehicle?: boolean };

export type ServerState = {
  version: string;
  name: string;
  port: number;
  max: number;
  uptime: number;
  players: Player[];
  extensions: string[];
  log: string[];
  address: string;
};

export type ServerFull = ServerSummary & { state: ServerState | null };
export type Command = { id: number; line: string; created_at: number; sent_at: number | null };
export type Download = {
  id: string;
  title: string;
  file: string;
  description: string;
  available: boolean;
  size: number | null;
  updated_at: number | null;
};
export type Version = {
  repo: string | null;
  latest: { kind: "release" | "commit"; label: string; title: string; date: string; url: string } | null;
};

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function detailText(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  // Les erreurs de validation de FastAPI : une liste de { loc, msg }.
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] as { loc?: unknown[]; msg?: string };
    const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : "";
    const names: Record<string, string> = { username: "pseudo", email: "e-mail", password: "mot de passe", name: "nom", line: "commande" };
    return `${names[field] ?? field} : ${first.msg ?? "valeur refusée"}`;
  }
  return null;
}

export async function api<T>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { "X-Vyron": "1" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(path, {
      method: options.method ?? (options.body !== undefined ? "POST" : "GET"),
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError(0, "Le site ne répond pas. Vérifie ta connexion, puis réessaie.");
  }
  const data = await res.json().catch(() => null);
  // Session expirée ou fermée ailleurs : l'application revient à la connexion.
  if (res.status === 401 && !path.startsWith("/api/auth/")) window.dispatchEvent(new Event("vyron:session-perdue"));
  if (!res.ok) {
    const text = detailText(data?.detail);
    throw new ApiError(res.status, text ? text.charAt(0).toUpperCase() + text.slice(1) + "." : `Erreur ${res.status}.`);
  }
  return data as T;
}
