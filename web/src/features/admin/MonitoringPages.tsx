import { Link } from "react-router";
import { BookingTag } from "@/components/BookingTag";
import { ShowTag } from "@/components/ShowTag";
import { dateTime, longDate, plural, rupees } from "@/lib/format";
import type { Activity, AdminBooking, AdminMovie, AdminShow, AdminTheatre } from "@/lib/types";
import { AdminList } from "./AdminList";
import { actionWords } from "./activity";

export const AdminTheatresPage = () => (
  <AdminList<AdminTheatre>
    title="Theatres"
    path="/theatres"
    searchLabel="Search by theatre, city or vendor"
    empty="Try a different search."
    columns={[
      ["Theatre", (item) => <Link to={`/theatres/${item.id}`}>{item.name}</Link>],
      ["City", (item) => item.city],
      ["Vendor", (item) => <Link to={`/admin/vendors/${item.vendor_id}`}>{item.business_name}</Link>],
      ["Screens", (item) => item.screens],
      ["Upcoming shows", (item) => item.upcoming_shows],
      ["Tickets sold", (item) => item.tickets_sold],
      ["Open", (item) => (item.is_active ? "Yes" : "Closed")],
    ]}
  />
);

export const AdminMoviesPage = () => (
  <AdminList<AdminMovie>
    title="Movies"
    path="/movies"
    searchLabel="Search by title"
    empty="Try a different search."
    columns={[
      ["Movie", (item) => <Link to={`/admin/movies/${item.id}`}>{item.title}</Link>],
      ["Released", (item) => longDate(item.release_date)],
      ["Added by", (item) => item.added_by ?? "CineVerse"],
      ["Theatres", (item) => item.theatres],
      ["Upcoming shows", (item) => item.upcoming_shows],
      ["Tickets sold", (item) => item.tickets_sold],
      ["Rating", (item) => (item.rating === null ? "None yet" : `${item.rating} from ${plural(item.reviews, "review")}`)],
    ]}
  />
);

export const AdminShowsPage = () => (
  <AdminList<AdminShow>
    title="Shows"
    path="/shows"
    searchLabel="Search by movie, theatre or city"
    filter={{
      name: "when",
      label: "Which shows",
      all: "Upcoming",
      options: [
        ["past", "Past"],
        ["cancelled", "Cancelled"],
      ],
    }}
    empty="Try a different search or filter."
    columns={[
      ["Movie", (item) => item.movie_title],
      ["Starts", (item) => dateTime(item.starts_at)],
      [
        "Where",
        (item) => (
          <>
            {item.theatre_name}, {item.screen_name}
            <small>
              {item.city}, {item.business_name}
            </small>
          </>
        ),
      ],
      ["Sold", (item) => `${item.sold} of ${item.seats}`],
      ["Status", (item) => <ShowTag show={item} />],
    ]}
  />
);

export const AdminBookingsPage = () => (
  <AdminList<AdminBooking>
    title="Bookings"
    path="/bookings"
    searchLabel="Search by booking ID, email, movie or theatre"
    filter={{
      name: "status",
      label: "Status",
      options: [
        ["CONFIRMED", "Confirmed"],
        ["CANCELLED", "Cancelled"],
      ],
    }}
    empty="Paid bookings appear here."
    columns={[
      [
        "Booking",
        (item) => (
          <>
            {item.booking_code}
            <small>{item.customer_email}</small>
          </>
        ),
      ],
      [
        "Show",
        (item) => (
          <>
            {item.movie_title}
            <small>
              {dateTime(item.starts_at)}, {item.theatre_name}
            </small>
          </>
        ),
      ],
      ["Seats", (item) => item.seats.join(", ")],
      ["Paid", (item) => rupees(item.total_paise)],
      ["Booked", (item) => dateTime(item.booked_at)],
      ["Status", (item) => <BookingTag status={item.status} />],
    ]}
  />
);

export const ActivityPage = () => (
  <AdminList<Activity>
    title="Activity"
    path="/activity"
    empty="Decisions by administrators and vendors appear here."
    columns={[
      ["When", (item) => dateTime(item.at)],
      ["Who", (item) => item.by],
      [
        "What",
        (item) => (
          <>
            {actionWords(item.action)} <strong>{item.target}</strong>
            {item.reason && <small>{item.reason}</small>}
          </>
        ),
      ],
    ]}
  >
    <p>Approvals, suspensions, cancelled shows and other decisions. Nothing here can be edited.</p>
  </AdminList>
);
