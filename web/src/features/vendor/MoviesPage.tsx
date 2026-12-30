import { Link } from "react-router";
import { ListTools, Pager, useListParams } from "@/components/ListTools";
import { Poster } from "@/components/Poster";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { useVendorData } from "@/lib/queries";
import type { MovieSummary, Page } from "@/lib/types";

export function MoviesPage() {
  const { search, filter, query, change } = useListParams("mine");
  const { data, error, isError, refetch } = useVendorData<Page<MovieSummary>>(`/movies?${query}`);
  return (
    <>
      <div className="detail-head">
        <h1>Movies</h1>
        <Link to="/vendor/movies/new" className="button">
          Add movie
        </Link>
      </div>
      <p>Every vendor shares this list. You can edit the movies you added.</p>
      <ListTools
        label="Search by title"
        search={search}
        filterLabel="Show"
        filter={filter}
        options={[["true", "Added by me"]]}
        onSearch={(value) => change({ search: value, page: "" })}
        onFilter={(value) => change({ mine: value, page: "" })}
      />
      {isError ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : !data ? (
        <Skeleton />
      ) : data.total === 0 ? (
        <EmptyState title="No movies found">Try another title, or add the movie yourself.</EmptyState>
      ) : (
        <>
          <ul className="movie-grid">
            {data.items.map((movie) => (
              <li key={movie.id}>
                <Link to={`/vendor/movies/${movie.id}`}>
                  <Poster title={movie.title} url={movie.poster_url} />
                  <strong>{movie.title}</strong>
                </Link>
                <span>
                  {movie.age_rating}, {movie.duration_min} min
                  {movie.mine && ", added by you"}
                </span>
              </li>
            ))}
          </ul>
          <Pager page={data.page} size={data.page_size} total={data.total} onPage={(page) => change({ page: String(page) })} />
        </>
      )}
    </>
  );
}
