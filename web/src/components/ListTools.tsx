import { type FormEvent, useCallback } from "react";
import { useSearchParams } from "react-router";

/** Keeps search, filter and page in the web address, so Back and refresh work. */
export function useListParams(filterName: string) {
  const [params, setParams] = useSearchParams();
  const change = useCallback(
    (values: Record<string, string>) =>
      setParams((current) => {
        const next = new URLSearchParams(current);
        for (const [name, value] of Object.entries(values)) {
          if (value) next.set(name, value);
          else next.delete(name);
        }
        return next;
      }),
    [setParams],
  );
  const search = params.get("search") ?? "";
  const filter = params.get(filterName) ?? "";
  const page = Math.max(1, Number.parseInt(params.get("page") ?? "1", 10) || 1);
  const query = new URLSearchParams({ search, page: String(page), ...(filter && { [filterName]: filter }) });
  return { search, filter, page, query: query.toString(), change };
}

interface Props {
  label: string;
  search: string;
  /** Leave the filter out when the list has only a search. */
  filterLabel?: string;
  filter?: string;
  options?: [value: string, label: string][];
  /** Words for no filter. */
  all?: string;
  onSearch: (value: string) => void;
  onFilter?: (value: string) => void;
}

export function ListTools({ label, search, filterLabel, filter, options, all = "All", onSearch, onFilter }: Props) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSearch(String(new FormData(event.currentTarget).get("search")).trim());
  }
  return (
    <form className="tools" role="search" onSubmit={submit}>
      <label>
        {label}
        <input key={search} name="search" type="search" defaultValue={search} maxLength={100} />
      </label>
      {options && (
        <label>
          {filterLabel}
          <select value={filter} onChange={(event) => onFilter?.(event.target.value)}>
            <option value="">{all}</option>
            {options.map(([value, text]) => (
              <option key={value} value={value}>
                {text}
              </option>
            ))}
          </select>
        </label>
      )}
      <button type="submit" className="button">
        Search
      </button>
    </form>
  );
}

export function Pager({ page, size, total, onPage }: { page: number; size: number; total: number; onPage: (page: number) => void }) {
  const last = Math.max(1, Math.ceil(total / size));
  if (last === 1) return null;
  return (
    <nav className="pager" aria-label="Pages">
      <button type="button" className="button button--quiet" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <span>
        Page {page} of {last}
      </span>
      <button type="button" className="button button--quiet" disabled={page >= last} onClick={() => onPage(page + 1)}>
        Next
      </button>
    </nav>
  );
}
