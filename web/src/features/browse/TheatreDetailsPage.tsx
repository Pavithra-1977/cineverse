import { Link, useParams, useSearchParams } from "react-router";
import { Poster } from "@/components/Poster";
import { Rating } from "@/components/Rating";
import { EmptyState, ErrorState, PageLoading, Skeleton } from "@/components/States";
import { duration } from "@/lib/format";
import { useBrowse } from "@/lib/queries";
import type { TheatreDetails, TheatreShows } from "@/lib/types";
import { Reviews } from "./Reviews";
import { DatePicker, ShowTimes } from "./ShowTimes";

export function TheatreDetailsPage() {
  const { id } = useParams();
  const { data, error, isError, refetch } = useBrowse<TheatreDetails>(`/theatres/${id}`);
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <PageLoading />;
  return (
    <div className="page">
      <h1>{data.name}</h1>
      <Rating rating={data.rating} reviews={data.reviews} />
      <dl className="details">
        <dt>Address</dt>
        <dd>
          {data.address}, {data.city}
          <br />
          <a
            href={`https://www.openstreetmap.org/?mlat=${data.latitude}&mlon=${data.longitude}#map=17/${data.latitude}/${data.longitude}`}
            target="_blank"
            rel="noreferrer"
          >
            Open map
          </a>
        </dd>
        {data.facilities.length > 0 && (
          <>
            <dt>Facilities</dt>
            <dd>{data.facilities.join(", ")}</dd>
          </>
        )}
        <dt>Screens</dt>
        <dd>{data.screens.join("; ")}</dd>
      </dl>
      <Playing theatreId={data.id} />
      <Reviews path={`/theatres/${data.id}`} />
    </div>
  );
}

function Playing({ theatreId }: { theatreId: string }) {
  const [params, setParams] = useSearchParams();
  const { data, error, isError, refetch, isPlaceholderData } = useBrowse<TheatreShows>(`/theatres/${theatreId}/shows`, {
    on: params.get("on"),
  });
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={4} />;
  return (
    <section>
      <h2>Showtimes</h2>
      {data.dates.length === 0 && <p>No shows are scheduled here at the moment.</p>}
      <DatePicker dates={data.dates} on={data.on} onPick={(on) => setParams({ on }, { replace: true, preventScrollReset: true })} />
      {data.dates.length > 0 && data.movies.length === 0 && (
        <EmptyState title="Nothing left on this date">Choose another date above.</EmptyState>
      )}
      <ul className="venues" aria-busy={isPlaceholderData}>
        {data.movies.map(({ movie, shows }) => (
          <li key={movie.id} className="venues__movie">
            <Poster title={movie.title} url={movie.poster_url} />
            <div>
              <h3>
                <Link to={`/movies/${movie.id}`}>{movie.title}</Link>
              </h3>
              <p>
                {movie.age_rating} · {duration(movie.duration_min)} · {movie.genres.join(", ")}
              </p>
              <ShowTimes shows={shows} />
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
