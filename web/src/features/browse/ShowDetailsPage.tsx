import { Link, useParams } from "react-router";
import { Poster } from "@/components/Poster";
import { ErrorState, PageLoading } from "@/components/States";
import { clock, dateTime, rupees, titleCase } from "@/lib/format";
import { useBrowse } from "@/lib/queries";
import type { ShowPageData } from "@/lib/types";

export function ShowDetailsPage() {
  const { id } = useParams();
  const { data, error, isError, refetch } = useBrowse<ShowPageData>(`/shows/${id}`);
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <PageLoading />;
  return (
    <div className="page movie-head">
      <Poster title={data.movie.title} url={data.movie.poster_url} />
      <div>
        <h1>
          <Link to={`/movies/${data.movie.id}`}>{data.movie.title}</Link>
        </h1>
        <dl className="details">
          <dt>Starts</dt>
          <dd>{dateTime(data.starts_at)}</dd>
          <dt>Ends by</dt>
          <dd>{clock(data.ends_at)}</dd>
          <dt>Where</dt>
          <dd>
            <Link to={`/theatres/${data.theatre_id}`}>{data.theatre_name}</Link>, {data.screen_name}
            <br />
            {data.address}
          </dd>
          <dt>Screen</dt>
          <dd>{data.screen_type}</dd>
          <dt>Language</dt>
          <dd>
            {data.language}, {data.format}
          </dd>
        </dl>
        <h2>Seats and prices</h2>
        <ul className="rows">
          {data.categories.map((item) => (
            <li key={item.category}>
              <strong>{titleCase(item.category)}</strong>
              <span>{item.available ? `${item.available} of ${item.seats} seats left` : "Sold out"}</span>
              <span className="price">{rupees(item.price_paise)}</span>
            </li>
          ))}
        </ul>
        {!data.open ? (
          <p>Ticket sales for this show are closed.</p>
        ) : data.available ? (
          <Link to={`/shows/${data.id}/seats`} className="button">
            Choose seats
          </Link>
        ) : (
          <p>This show is sold out.</p>
        )}
      </div>
    </div>
  );
}
