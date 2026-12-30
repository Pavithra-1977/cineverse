import { Link } from "react-router";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { plural } from "@/lib/format";
import { useVendorData } from "@/lib/queries";
import type { TheatreSummary } from "@/lib/types";

export function TheatresPage() {
  const { data, error, isError, refetch } = useVendorData<TheatreSummary[]>("/theatres");
  return (
    <>
      <div className="detail-head">
        <h1>Theatres</h1>
        <Link to="/vendor/theatres/new" className="button">
          Add theatre
        </Link>
      </div>
      {isError ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : !data ? (
        <Skeleton />
      ) : data.length === 0 ? (
        <EmptyState title="No theatres yet">Add one to set up its screens and seats.</EmptyState>
      ) : (
        <ul className="rows">
          {data.map((theatre) => (
            <li key={theatre.id}>
              <div>
                <Link to={`/vendor/theatres/${theatre.id}`} className="rows__title">
                  {theatre.name}
                </Link>
                <p>
                  {theatre.address}, {theatre.city}
                </p>
              </div>
              <p>
                {plural(theatre.screens, "screen")}, {plural(theatre.upcoming_shows, "upcoming show")}
                {!theatre.is_active && <strong> · Closed</strong>}
              </p>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
