import { create } from "zustand";

interface PicksState {
  showId: string | null;
  seatIds: string[];
  /** Replaces the choice. Choosing for another show forgets the first one. */
  pick: (showId: string, seatIds: string[]) => void;
}

/** Seats someone has chosen but not held. Kept here so logging in doesn't lose them. */
export const usePicks = create<PicksState>()((set) => ({
  showId: null,
  seatIds: [],
  pick: (showId, seatIds) => set({ showId, seatIds }),
}));
