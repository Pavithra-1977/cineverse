import { Link } from "react-router";
import { ListTools, Pager, useListParams } from "@/components/ListTools";
import { Rating } from "@/components/Rating";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { useBrowse, useOptions } from "@/lib/queries";
import type { City, Page, TheatreCard } from "@/lib/types";
import { NearbyTheatres } from "./NearbyTheatres";
import { NeedCity } from "./NeedCity";

export const TheatreListPage = () => (
  <div className="page">
    <h1>Theatres</h1>
    <NeedCity>
      {(city) => (
        <>
          <NearbyTheatres city={city} />
          <AllTheatres city={city} />
        </>
      )}
    </NeedCity>
  </div>
);

function AllTheatres({ city }: { city: City }) {
  const { search, filter, page, change } = useListParams("facility");
  const options = useOptions();
  const { data, error, isError, refetch } = useBrowse<Page<TheatreCard>>("/theatres", {
    city_id: city.id,
    search,
    facility: filter,
    page,
  });
  return (
    <section>
      <h2>All theatres in {city.name}</h2>
      <ListTools
        label="Search by name or area"
        search={search}
        filterLabel="Facility"
        filter={filter}
        options={(options.data?.facilities ?? []).map((facility) => [facility, facility])}
        onSearch={(value) => change({ search: value, page: "" })}
        onFilter={(value) => change({ facility: value, page: "" })}
      />
      {isError ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : !data ? (
        <Skeleton />
      ) : data.total === 0 ? (
        <EmptyState title="No theatres found">
          {search || filter ? "Try a different search or facility." : `No theatre in ${city.name} has joined yet.`}
        </EmptyState>
      ) : (
        <>
          <ul className="rows">
            {data.items.map((theatre) => (
              <li key={theatre.id}>
                <div>
                  <Link to={`/theatres/${theatre.id}`} className="rows__title">
                    {theatre.name}
                  </Link>
                  <p>{theatre.address}</p>
                  <p>{theatre.facilities.join(", ")}</p>
                </div>
                <Rating rating={theatre.rating} reviews={theatre.reviews} />
              </li>
            ))}
          </ul>
          <Pager page={data.page} size={data.page_size} total={data.total} onPage={(next) => change({ page: String(next) })} />
        </>
      )}
    </section>
  );
}
