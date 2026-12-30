import type { FormEvent } from "react";
import { useSearchParams } from "react-router";
import { useChosenCity } from "@/components/CityPicker";
import { Pager } from "@/components/ListTools";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { useBrowse, useOptions } from "@/lib/queries";
import type { MovieCard, Page } from "@/lib/types";
import { MovieGrid } from "./MovieGrid";

const SECTIONS = [
  ["showing", "Showing now"],
  ["upcoming", "Coming soon"],
  ["all", "All movies"],
] as const;

export function MovieListPage() {
  const [params, setParams] = useSearchParams();
  const { city } = useChosenCity();
  const options = useOptions();
  const read = (name: string) => params.get(name) ?? "";
  const section = SECTIONS.find(([key]) => key === read("section"))?.[0] ?? "showing";
  const filters = { search: read("search"), genre: read("genre"), language: read("language"), format: read("format") };
  const { data, error, isError, refetch, isPlaceholderData } = useBrowse<Page<MovieCard>>("/movies", {
    section,
    city_id: city?.id,
    ...filters,
    page: read("page"),
  });

  const change = (values: Record<string, string>) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (!("page" in values)) next.delete("page");
      for (const [name, value] of Object.entries(values)) {
        if (value) next.set(name, value);
        else next.delete(name);
      }
      return next;
    });

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    change({ search: String(new FormData(event.currentTarget).get("search")).trim() });
  }

  const filtered = Object.values(filters).some(Boolean);
  const lists = [
    ["genre", "Genre", options.data?.genres],
    ["language", "Language", options.data?.languages],
    ["format", "Format", options.data?.formats],
  ] as const;

  return (
    <div className="page">
      <h1>{city && section === "showing" ? `Movies in ${city.name}` : "Movies"}</h1>
      <div className="dates" role="group" aria-label="Which movies">
        {SECTIONS.map(([key, label]) => (
          <button key={key} type="button" aria-pressed={key === section} onClick={() => change({ section: key })}>
            {label}
          </button>
        ))}
      </div>
      <form className="tools" role="search" onSubmit={search}>
        <label>
          Movie or person
          <input key={filters.search} type="search" name="search" defaultValue={filters.search} maxLength={100} />
        </label>
        {lists.map(([name, label, values]) => (
          <label key={name}>
            {label}
            <select value={filters[name]} onChange={(event) => change({ [name]: event.target.value })}>
              <option value="">Any</option>
              {values?.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
        ))}
        <button type="submit" className="button">
          Search
        </button>
      </form>
      {isError ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : !data ? (
        <Skeleton lines={6} />
      ) : (
        <div aria-busy={isPlaceholderData}>
          <p role="status" className="field__note">
            {data.total === 1 ? "1 movie" : `${data.total} movies`}
          </p>
          {data.total === 0 && (
            <EmptyState title="No movies found">
              {filtered ? "Try fewer filters, or look under All movies." : "Nothing is on sale here yet. Try another city or Coming soon."}
            </EmptyState>
          )}
          <MovieGrid movies={data.items} upcoming={section === "upcoming"} />
          <Pager page={data.page} size={data.page_size} total={data.total} onPage={(page) => change({ page: String(page) })} />
        </div>
      )}
    </div>
  );
}
