import { LocateFixed } from "lucide-react";
import { Link } from "react-router";
import { ErrorState, Skeleton } from "@/components/States";
import { useBrowse } from "@/lib/queries";
import type { City, NearbyTheatres as Nearby } from "@/lib/types";
import { usePosition } from "@/stores/position";

/** Asks for the visitor's position only when they press the button. */
export function PositionButton({ measuredFrom, city }: { measuredFrom?: "you" | "city"; city: City }) {
  const { position, status, ask, forget } = usePosition();
  return (
    <div className="position">
      {position ? (
        <button type="button" className="link" onClick={forget}>
          Stop using my location
        </button>
      ) : (
        <button type="button" className="link" disabled={status === "asking"} onClick={ask}>
          <LocateFixed size={18} aria-hidden /> {status === "asking" ? "Finding you…" : "Use my location"}
        </button>
      )}
      <p role="status">
        {status === "refused" && `We couldn't get your location, so distances are from the centre of ${city.name}.`}
        {position && measuredFrom === "city" && `You seem to be far from ${city.name}, so distances are from its centre.`}
      </p>
    </div>
  );
}

export function NearbyTheatres({ city }: { city: City }) {
  const position = usePosition((state) => state.position);
  const { data, error, isError, refetch } = useBrowse<Nearby>("/theatres/recommended", { city_id: city.id, ...position });
  return (
    <section aria-labelledby="best-theatres">
      <h2 id="best-theatres">{data?.measured_from === "you" ? "Best theatres near you" : `Best theatres in ${city.name}`}</h2>
      <PositionButton measuredFrom={data?.measured_from} city={city} />
      {isError ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : !data ? (
        <Skeleton lines={3} />
      ) : data.items.length === 0 ? (
        <p>No theatre in {city.name} has shows on sale this week.</p>
      ) : (
        <>
          <ol className="best">
            {data.items.map((theatre) => (
              <li key={theatre.id}>
                <Link to={`/theatres/${theatre.id}`}>{theatre.name}</Link>
                <p>{theatre.reason}</p>
              </li>
            ))}
          </ol>
          <p className="field__note">Ranked by distance, reviews, choice of shows, price and seats left.</p>
        </>
      )}
    </section>
  );
}
