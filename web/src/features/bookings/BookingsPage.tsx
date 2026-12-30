import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { Pager } from "@/components/ListTools";
import { Poster } from "@/components/Poster";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { api } from "@/lib/api";
import { dateTime, rupees } from "@/lib/format";
import type { Booking, Page } from "@/lib/types";

export function BookingsPage() {
  const [params, setParams] = useSearchParams();
  const when = params.get("when") === "past" ? "past" : "upcoming";
  const page = Math.max(1, Number.parseInt(params.get("page") ?? "1", 10) || 1);
  const { data, error, isError, refetch } = useQuery({
    queryKey: ["bookings", when, page],
    queryFn: ({ signal }) => api<Page<Booking>>(`/me/bookings?when=${when}&page=${page}`, { signal }),
    staleTime: 0,
  });

  return (
    <section className="page">
      <h1>My bookings</h1>
      <div className="dates" role="group" aria-label="Which bookings">
        {(["upcoming", "past"] as const).map((name) => (
          <button key={name} type="button" aria-pressed={when === name} onClick={() => setParams({ when: name })}>
            {name === "upcoming" ? "Upcoming" : "Past and cancelled"}
          </button>
        ))}
      </div>
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <Skeleton lines={5} />}
      {data?.total === 0 && (
        <EmptyState title={when === "upcoming" ? "Nothing booked yet" : "No past bookings"}>
          {when === "upcoming" ? <Link to="/movies">Find a movie</Link> : "Shows you have been to will appear here."}
        </EmptyState>
      )}
      <ul className="booking-list">
        {data?.items.map((booking) => (
          <li key={booking.id}>
            <Poster title={booking.movie_title} url={booking.poster_url} />
            <div>
              <h2>
                <Link to={booking.status === "PENDING" ? `/checkout/${booking.id}` : `/bookings/${booking.id}`}>
                  {booking.movie_title}
                </Link>
              </h2>
              <p>{dateTime(booking.starts_at)}</p>
              <p>
                {booking.theatre_name}, {booking.screen_name}. Seats {booking.seats.map((seat) => seat.label).join(", ")}
              </p>
              <p>
                {booking.status === "CANCELLED" && <strong>Cancelled. </strong>}
                {booking.status === "PENDING" && <strong>Not paid yet. </strong>}
                {booking.booking_code}, {rupees(booking.total_paise)}
              </p>
            </div>
          </li>
        ))}
      </ul>
      {data && (
        <Pager
          page={data.page}
          size={data.page_size}
          total={data.total}
          onPage={(next) => setParams({ when, page: String(next) })}
        />
      )}
    </section>
  );
}
