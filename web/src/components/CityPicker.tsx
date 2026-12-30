import { useMutation, useQueryClient } from "@tanstack/react-query";
import { MapPin } from "lucide-react";
import { api } from "@/lib/api";
import { useCities, useMe } from "@/lib/queries";
import type { Me } from "@/lib/types";
import { useCity } from "@/stores/city";
import { useSession } from "@/stores/session";

/** The chosen city: from the profile when logged in, otherwise from this browser. */
export function useChosenCity() {
  const { cityId, choose } = useCity();
  const me = useMe();
  const cities = useCities();
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (city_id: string) => api<Me>("/me", { method: "PATCH", body: { city_id } }),
    onSuccess: (updated) => client.setQueryData(["me", updated.id], updated),
  });
  const ready = useSession((state) => state.ready);
  const chosen = me.data?.city_id ?? cityId;
  return {
    cities,
    /** True until we know if the profile has a city, so nobody is asked to choose one they already saved. */
    waiting: cities.isPending || (!chosen && (!ready || me.isLoading)),
    city: cities.data?.find((city) => city.id === chosen) ?? null,
    choose: (id: string) => {
      choose(id);
      if (me.data) save.mutate(id);
    },
    failed: save.isError,
  };
}

export function CityPicker() {
  const { cities, city, choose } = useChosenCity();
  return (
    <label className="city-picker">
      <MapPin size={18} aria-hidden />
      <span className="visually-hidden">Your city</span>
      <select value={city?.id ?? ""} disabled={!cities.data} onChange={(event) => choose(event.target.value)}>
        <option value="" disabled>
          {cities.isError ? "Cities unavailable" : "Choose city"}
        </option>
        {cities.data?.map((item) => (
          <option key={item.id} value={item.id}>
            {item.name}
          </option>
        ))}
      </select>
    </label>
  );
}
