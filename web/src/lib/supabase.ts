import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;

if (!url || !key) {
  throw new Error("Copy web/.env.example to web/.env and fill in the Supabase settings.");
}

/** Used only for logging in. All other data comes from our own backend. */
export const supabase = createClient(url, key);
