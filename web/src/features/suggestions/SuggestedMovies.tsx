import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { ErrorState, MoviesLoading } from "@/components/States";
import { MovieGrid } from "@/features/browse/MovieGrid";
import { api } from "@/lib/api";
import type { City, MovieSuggestions } from "@/lib/types";

/** Movies picked for this customer, each with the reason it was picked. */
export function SuggestedMovies({ city, userId }: { city: City; userId: string }) {
  const { data, error, isError, refetch } = useQuery({
    queryKey: ["suggestions", userId, city.id],
    queryFn: ({ signal }) => api<MovieSuggestions>(`/me/recommendations?city_id=${city.id}`, { signal }),
  });
  if (data?.items.length === 0) return null; // "Showing now" already says that nothing is left.
  const personal = data?.based_on === "you";
  const rated = data?.items.some((movie) => movie.rating !== null);
  const title = !data || personal ? "Suggested for you" : `${rated ? "Top rated" : "New"} in ${city.name}`;
  return (
    <section aria-labelledby="suggested">
      <div className="shelf-head">
        <h2 id="suggested">{title}</h2>
        <Link to="/profile#preferences">{data?.has_preferences ? "Change what you like" : "Choose what you like"}</Link>
      </div>
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <MoviesLoading count={5} />}
      {data && !personal && <p>Tell us what you like, and we'll pick movies for you.</p>}
      {data && <MovieGrid movies={data.items} />}
      {personal && (
        <p className="field__note">Picked from what you like, your bookings and other people's reviews.</p>
      )}
    </section>
  );
}
