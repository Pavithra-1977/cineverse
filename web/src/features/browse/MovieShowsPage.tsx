import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { Rating } from "@/components/Rating";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { rupees } from "@/lib/format";
import { useBrowse } from "@/lib/queries";
import type { City, MovieDetails, MovieShows } from "@/lib/types";
import { usePosition } from "@/stores/position";
import { PositionButton } from "./NearbyTheatres";
import { NeedCity } from "./NeedCity";
import { DatePicker, ShowTimes } from "./ShowTimes";

type Theatre = MovieShows["theatres"][number];

const SORTS: Record<string, [label: string, order: (a: Theatre, b: Theatre) => number]> = {
  best: ["Best match", (a, b) => b.score - a.score],
  near: ["Nearest", (a, b) => a.distance_km - b.distance_km],
  price: ["Lowest price", (a, b) => a.from_paise - b.from_paise],
  rating: ["Best reviewed", (a, b) => (b.rating ?? 0) - (a.rating ?? 0)],
};

export function MovieShowsPage() {
  const { id } = useParams();
  const movie = useBrowse<MovieDetails>(`/movies/${id}`);
  if (movie.isError) return <ErrorState error={movie.error} onRetry={movie.refetch} />;
  return (
    <div className="page">
      <p>
        <Link to={`/movies/${id}`}>About this movie</Link>
      </p>
      <h1>{movie.data?.title ?? "Showtimes"}</h1>
      <NeedCity>{(city) => <Times key={city.id} movieId={id!} city={city} />}</NeedCity>
    </div>
  );
}

function Times({ movieId, city }: { movieId: string; city: City }) {
  const [params, setParams] = useSearchParams();
  const [sort, setSort] = useState("best");
  const position = usePosition((state) => state.position);
  const { data, error, isError, refetch, isPlaceholderData } = useBrowse<MovieShows>(`/movies/${movieId}/shows`, {
    city_id: city.id,
    on: params.get("on"),
    ...position,
  });
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={6} />;
  if (data.dates.length === 0) {
    return <EmptyState title={`No shows in ${city.name}`}>Try another city from the menu at the top.</EmptyState>;
  }
  return (
    <>
      <DatePicker dates={data.dates} on={data.on} onPick={(on) => setParams({ on }, { replace: true })} />
      <div className="sorting">
        <label>
          Sort theatres by
          <select value={sort} onChange={(event) => setSort(event.target.value)}>
            {Object.entries(SORTS).map(([key, [label]]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <PositionButton measuredFrom={data.measured_from} city={city} />
      </div>
      {data.theatres.length === 0 && <EmptyState title="Nothing left on this date">Choose another date above.</EmptyState>}
      <ul className="venues" aria-busy={isPlaceholderData}>
        {data.theatres.toSorted(SORTS[sort]![1]).map((theatre) => (
          <li key={theatre.id}>
            <div className="venues__head">
              <h2>
                <Link to={`/theatres/${theatre.id}`}>{theatre.name}</Link>
              </h2>
              <span className="price">From {rupees(theatre.from_paise)}</span>
            </div>
            <Rating rating={theatre.rating} reviews={theatre.reviews} />
            <p>{theatre.reason}</p>
            <ShowTimes shows={theatre.shows} />
          </li>
        ))}
      </ul>
    </>
  );
}
