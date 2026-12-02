import { API_BASE_URL } from "@/lib/api";

/**
 * Sessions par cookies HttpOnly.
 *
 * Les vrais jetons ne sont plus jamais lisibles par le JavaScript : le serveur les place dans
 * des cookies HttpOnly. Le localStorage ne garde qu'un marqueur sans valeur de sécurité, pour
 * que l'interface sache qu'une session existe (affichage du menu, redirections).
 *
 * Ce module enveloppe `fetch` pour les appels vers l'API : il envoie les cookies, ajoute
 * l'en-tête anti-CSRF, retire un éventuel « Bearer cookie-session », et renouvelle la session
 * une fois si l'API répond 401.
 */
export const SESSION_MARKER = "cookie-session";
const CSRF_HEADER = "X-Requested-With";
const CSRF_VALUE = "portfolio";

let installed = false;
let refreshing: Promise<boolean> | null = null;

export function markSignedIn() {
  localStorage.setItem("access_token", SESSION_MARKER);
}

export function markSignedOut() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("token");
}

function isFakeBearer(value: string | null): boolean {
  return !!value && /^Bearer\s*(cookie-session|null|undefined)?\s*$/i.test(value.trim());
}

export function installAuthFetch() {
  if (installed || typeof window === "undefined") return;
  installed = true;

  // Anciennes sessions : un vrai jeton en localStorage est supprimé, il faut se reconnecter.
  const stored = localStorage.getItem("access_token");
  if (stored && stored !== SESSION_MARKER) markSignedOut();
  localStorage.removeItem("refresh_token");

  const original = window.fetch.bind(window);

  const refreshSession = (): Promise<boolean> => {
    if (!refreshing) {
      refreshing = original(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { [CSRF_HEADER]: CSRF_VALUE },
      })
        .then((r) => r.ok)
        .catch(() => false)
        .finally(() => {
          refreshing = null;
        });
    }
    return refreshing;
  };

  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : null;
    if (!url || !url.startsWith(API_BASE_URL)) return original(input, init);

    const path = url.slice(API_BASE_URL.length);
    const headers = new Headers(init?.headers);
    if (isFakeBearer(headers.get("Authorization"))) headers.delete("Authorization");
    headers.set(CSRF_HEADER, CSRF_VALUE);

    // /api/* répond avec un CORS ouvert (« * ») incompatible avec l'envoi de cookies.
    const withCookies = !path.startsWith("/api/");
    const send = () => original(url, { ...init, headers, ...(withCookies ? { credentials: "include" as const } : {}) });

    let response = await send();

    const isAuthRoute = path.startsWith("/auth/login") || path.startsWith("/auth/refresh") || path.startsWith("/auth/logout");
    if (response.status === 401 && withCookies && !isAuthRoute && localStorage.getItem("access_token") === SESSION_MARKER) {
      if (await refreshSession()) {
        response = await send();
      } else {
        markSignedOut();
      }
    }
    return response;
  };
}
