import { Link, useSearchParams } from "react-router";
import { Pager } from "@/components/ListTools";
import { ShowTag } from "@/components/ShowTag";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { dateTime, rupees } from "@/lib/format";
import { useVendorData } from "@/lib/queries";
import type { Page, Show, TheatreSummary } from "@/lib/types";

const priceRange = (show: Show) => {
  const prices = Object.values(show.prices);
  const [low, high] = [Math.min(...prices), Math.max(...prices)];
  return low === high ? rupees(low) : `${rupees(low)} to ${rupees(high)}`;
};

export function ShowsPage() {
  const [params, setParams] = useSearchParams();
  const theatres = useVendorData<TheatreSummary[]>("/theatres");
  const { data, error, isError, refetch } = useVendorData<Page<Show>>(`/shows?${params}`);
  const change = (name: string, value: string) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (name !== "page") next.delete("page");
      if (value) next.set(name, value);
      else next.delete(name);
      return next;
    });
  const theatre = params.get("theatre_id") ?? "";
  return (
    <>
      <div className="detail-head">
        <h1>Shows</h1>
        <Link to={`/vendor/shows/new${theatre && `?theatre=${theatre}`}`} className="button">
          Schedule a show
        </Link>
      </div>
      <div className="tools">
        <label>
          Theatre
          <select value={theatre} onChange={(event) => change("theatre_id", event.target.value)}>
            <option value="">All theatres</option>
            {theatres.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Date
          <input type="date" value={params.get("on") ?? ""} onChange={(event) => change("on", event.target.value)} />
        </label>
      </div>
      {isError ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : !data ? (
        <Skeleton />
      ) : data.total === 0 ? (
        <EmptyState title="No shows here">
          {params.get("on") ? "Nothing is scheduled on that date." : "Shows you schedule will appear here."}
        </EmptyState>
      ) : (
        <>
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Shows">
            <table>
              <thead>
                <tr>
                  <th>Movie</th>
                  <th>Starts</th>
                  <th>Where</th>
                  <th>Prices</th>
                  <th>Sold</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((show) => (
                  <tr key={show.id}>
                    <td>
                      <Link to={`/vendor/shows/${show.id}`}>{show.movie_title}</Link>
                      <br />
                      {show.language}, {show.format}
                    </td>
                    <td>{dateTime(show.starts_at)}</td>
                    <td>
                      {show.theatre_name}
                      <br />
                      {show.screen_name}
                    </td>
                    <td>{priceRange(show)}</td>
                    <td>
                      {show.sold} of {show.seats}
                    </td>
                    <td>
                      <ShowTag show={show} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager page={data.page} size={data.page_size} total={data.total} onPage={(page) => change("page", String(page))} />
        </>
      )}
    </>
  );
}
