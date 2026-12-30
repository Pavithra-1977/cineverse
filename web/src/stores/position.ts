import { create } from "zustand";

interface PositionState {
  /** Kept only while this page is open. It is never saved. */
  position: { latitude: number; longitude: number } | null;
  status: "idle" | "asking" | "refused";
  ask: () => void;
  forget: () => void;
}

export const usePosition = create<PositionState>()((set) => ({
  position: null,
  status: "idle",
  ask: () => {
    if (!navigator.geolocation) return set({ status: "refused" });
    set({ status: "asking" });
    navigator.geolocation.getCurrentPosition(
      ({ coords }) =>
        set({
          status: "idle",
          // About 100 metres is close enough to compare theatres.
          position: { latitude: Number(coords.latitude.toFixed(3)), longitude: Number(coords.longitude.toFixed(3)) },
        }),
      () => set({ status: "refused" }),
      { timeout: 10_000, maximumAge: 300_000 },
    );
  },
  forget: () => set({ position: null, status: "idle" }),
}));
