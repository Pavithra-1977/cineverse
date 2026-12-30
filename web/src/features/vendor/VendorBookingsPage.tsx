import { Link, useSearchParams } from "react-router";
import { BookingTag } from "@/components/BookingTag";
import { ListTools, Pager, useListParams } from "@/components/ListTools";
import { type Column, RecordTable } from "@/components/RecordTable";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { dateTime, rupees } from "@/lib/format";
import { useVendorData } from "@/lib/queries";
import type { Page, SoldBooking } from "@/lib/types";

export const BOOKING_COLUMNS: Column<SoldBooking>[] = [
  [
    "Booking",
    (item) => (
      <>
        {item.booking_code}
        <small>{item.customer_name}</small>
      </>
    ),
  ],
  [
    "Show",
    (item) => (
      <>
        <Link to={`/vendor/shows/${item.show_id}`}>{item.movie_title}</Link>
        <small>
          {dateTime(item.starts_at)}, {item.theatre_name}
        </small>
      </>
    ),
  ],
  ["Seats", (item) => item.seats.join(", ")],
  ["Tickets", (item) => rupees(item.ticket_paise)],
  ["Booked", (item) => dateTime(item.booked_at)],
  ["Status", (item) => <BookingTag status={item.status} />],
];

export function VendorBookingsPage() {
  const list = useListParams("status");
  const [params] = useSearchParams();
  const show = params.get("show_id") ?? "";
  const { data, error, isError, refetch } = useVendorData<Page<SoldBooking>>(
    `/bookings?${list.query}${show && `&show_id=${encodeURIComponent(show)}`}`,
  );
  return (
    <>
      <h1>Bookings</h1>
      {show && (
        <p>
          Only one show's bookings are listed. <Link to="/vendor/bookings">See all bookings</Link>
        </p>
      )}
      <ListTools
        label="Search by booking ID, customer or movie"
        search={list.search}
        filterLabel="Status"
        filter={list.filter}
        options={[
          ["CONFIRMED", "Confirmed"],
          ["CANCELLED", "Cancelled"],
        ]}
        onSearch={(search) => list.change({ search, page: "" })}
        onFilter={(status) => list.change({ status, page: "" })}
      />
      {isError && <ErrorState error={error} onRetry={refetch} />}
      {!data && !isError && <Skeleton lines={6} />}
      {data?.total === 0 && (
        <EmptyState title="No bookings found">Paid bookings for your shows appear here.</EmptyState>
      )}
      {data && data.items.length > 0 && <RecordTable label="Bookings" columns={BOOKING_COLUMNS} items={data.items} />}
      {data && (
        <Pager
          page={data.page}
          size={data.page_size}
          total={data.total}
          onPage={(page) => list.change({ page: String(page) })}
        />
      )}
    </>
  );
}
