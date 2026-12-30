import { create } from "zustand";
import { supabase } from "@/lib/supabase";

interface SessionState {
  ready: boolean;
  userId: string | null;
}

export const useSession = create<SessionState>(() => ({ ready: false, userId: null }));

/** Follows Supabase: fires on load, login, logout, and in other open tabs. */
export function watchSession(onUserChange: () => void) {
  const { data } = supabase.auth.onAuthStateChange((_event, session) => {
    const userId = session?.user.id ?? null;
    const before = useSession.getState();
    useSession.setState({ ready: true, userId });
    // Never show one person's saved data to the next.
    if (before.ready && before.userId !== userId) onUserChange();
  });
  return () => data.subscription.unsubscribe();
}
