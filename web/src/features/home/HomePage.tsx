import { Link } from "react-router";
import { useChosenCity } from "@/components/CityPicker";
import { ErrorState, MoviesLoading, Skeleton } from "@/components/States";
import { MovieGrid } from "@/features/browse/MovieGrid";
import { NearbyTheatres } from "@/features/browse/NearbyTheatres";
import { ChooseCity } from "@/features/browse/NeedCity";
import { SuggestedMovies } from "@/features/suggestions/SuggestedMovies";
import { useBrowse, useMe } from "@/lib/queries";
import type { City, MovieCard, Page } from "@/lib/types";

export function HomePage() {
  const { cities, city, failed, waiting } = useChosenCity();
  const me = useMe();
  const canApply = !waiting && (!me.data || me.data.role === "USER");
  return (
    <>
      <section className="marquee">
        <div className="marquee__board">
          <h1>{city ? `Take your seat, ${city.name}` : "Where are you watching?"}</h1>
          <p>
            {city
              ? "See what's on, compare prices and find a good theatre nearby."
              : "Pick your city and we'll remember it for next time."}
          </p>
        </div>
      </section>
      <div className="page">
        {waiting && <Skeleton />}
        {cities.isError && <ErrorState error={cities.error} onRetry={() => cities.refetch()} />}
        <p role="status">{failed && "We couldn't save your city to your profile. It's kept on this device."}</p>
        {!waiting &&
          cities.data &&
          (city ? (
            <>
              {me.data?.role === "USER" && <SuggestedMovies city={city} userId={me.data.id} />}
              <Shelf section="showing" title="Showing now" empty={`Nothing is on sale in ${city.name} yet.`} city={city} />
              <NearbyTheatres city={city} />
              <Shelf section="upcoming" title="Coming soon" empty="Nothing announced yet." city={city} />
            </>
          ) : (
            <ChooseCity />
          ))}
      </div>
      {canApply && (
        <section className="page vendor-call">
          <div>
            <h2>Run a theatre?</h2>
            <p>List your screens on CineVerse. An administrator checks every application.</p>
          </div>
          <Link to={me.data ? "/vendor/apply" : "/vendor/register"} className="button">
            Register your theatre
          </Link>
        </section>
      )}
    </>
  );
}

function Shelf({ section, title, empty, city }: { section: "showing" | "upcoming"; title: string; empty: string; city: City }) {
  const { data, error, isError, refetch } = useBrowse<Page<MovieCard>>("/movies", { section, city_id: city.id });
  return (
    <section>
      <div className="shelf-head">
        <h2>{title}</h2>
        <Link to={`/movies?section=${section}`}>
          See all <span className="visually-hidden">{title.toLowerCase()}</span>
        </Link>
      </div>
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <MoviesLoading />}
      {data?.total === 0 && <p>{empty}</p>}
      {data && <MovieGrid movies={data.items.slice(0, 10)} upcoming={section === "upcoming"} />}
    </section>
  );
}
