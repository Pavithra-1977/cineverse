import { Link } from "react-router";
import { Numbers } from "@/components/Numbers";
import { type Column, RecordTable } from "@/components/RecordTable";
import { ShowTag } from "@/components/ShowTag";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { dateTime, rupees } from "@/lib/format";
import { useVendorData } from "@/lib/queries";
import type { UpcomingShow, VendorDashboard } from "@/lib/types";
import { BOOKING_COLUMNS } from "./VendorBookingsPage";

const SHOW_COLUMNS: Column<UpcomingShow>[] = [
  ["Movie", (show) => <Link to={`/vendor/shows/${show.id}`}>{show.movie_title}</Link>],
  ["Starts", (show) => dateTime(show.starts_at)],
  ["Where", (show) => `${show.theatre_name}, ${show.screen_name}`],
  ["Sold", (show) => `${show.sold} of ${show.seats}`],
  ["Status", (show) => <ShowTag show={show} />],
];

export function VendorHome() {
  const { data, error, isError, refetch } = useVendorData<VendorDashboard>("/dashboard");
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={6} />;
  return (
    <>
      <h1>{data.business_name}</h1>
      <Numbers
        items={[
          ["Theatres", data.theatres],
          ["Screens", data.screens],
          ["Shows", data.shows],
          ["Bookings", data.bookings],
          ["Tickets sold", data.tickets_sold],
          ["Ticket revenue", rupees(data.revenue_paise)],
        ]}
      />
      {data.theatres === 0 && (
        <EmptyState title="Add your first theatre">
          Then add a screen, arrange its seats, and schedule a show. <Link to="/vendor/theatres/new">Add a theatre</Link>
        </EmptyState>
      )}
      {data.theatres > 0 && (
        <>
          <h2>Upcoming shows</h2>
          {data.upcoming_shows.length ? (
            <RecordTable label="Upcoming shows" columns={SHOW_COLUMNS} items={data.upcoming_shows} />
          ) : (
            <p>
              Nothing is scheduled. <Link to="/vendor/shows/new">Schedule a show</Link>
            </p>
          )}
          <h2>Recent bookings</h2>
          {data.recent_bookings.length ? (
            <>
              <RecordTable label="Recent bookings" columns={BOOKING_COLUMNS} items={data.recent_bookings} />
              <p className="after-table">
                <Link to="/vendor/bookings">All bookings</Link> or <Link to="/vendor/analytics">see your sales</Link>
              </p>
            </>
          ) : (
            <p>Bookings appear here once customers pay.</p>
          )}
        </>
      )}
    </>
  );
}
