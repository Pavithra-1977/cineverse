import type { ReactNode } from "react";
import { useChosenCity } from "@/components/CityPicker";
import { ErrorState, Skeleton } from "@/components/States";
import type { City } from "@/lib/types";

/** Shows the page once a city is chosen, and asks for one if not. */
export function NeedCity({ children }: { children: (city: City) => ReactNode }) {
  const { cities, city, waiting } = useChosenCity();
  if (cities.isError) return <ErrorState error={cities.error} onRetry={cities.refetch} />;
  if (waiting) return <Skeleton />;
  return city ? children(city) : <ChooseCity />;
}

export function ChooseCity() {
  const { cities, choose } = useChosenCity();
  return (
    <section>
      <h2>Choose your city</h2>
      <div className="cities">
        {cities.data?.map((item) => (
          <button key={item.id} type="button" className="city" onClick={() => choose(item.id)}>
            <strong>{item.name}</strong>
            <span>{item.state}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
