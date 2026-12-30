import { AuthClient } from "@supabase/auth-js";

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;

if (!url || !key) {
  throw new Error("Copy web/.env.example to web/.env and fill in the Supabase settings.");
}

/**
 * Used only for logging in. All other data comes from our own backend, so this is just the
 * login part of Supabase's library. The rest would make every first visit slower.
 */
export const supabase = {
  auth: new AuthClient({
    url: new URL("/auth/v1", url).href,
    headers: { apikey: key, Authorization: `Bearer ${key}` },
    storageKey: `sb-${new URL(url).hostname.split(".")[0]}-auth-token`, // the library's usual name
    flowType: "implicit",
    autoRefreshToken: true,
    persistSession: true,
    detectSessionInUrl: true,
  }),
};
