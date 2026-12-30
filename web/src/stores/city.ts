import { create } from "zustand";
import { persist } from "zustand/middleware";

interface CityState {
  cityId: string | null;
  choose: (cityId: string) => void;
}

export const useCity = create<CityState>()(
  persist((set) => ({ cityId: null, choose: (cityId) => set({ cityId }) }), { name: "cineverse-city" }),
);
