import { Link } from "react-router";
import { dateTime, plural, rupees, titleCase } from "@/lib/format";
import type { Booking } from "@/lib/types";

export const BookingFacts = ({ booking }: { booking: Booking }) => (
  <dl className="details">
    <dt>Movie</dt>
    <dd>
      <Link to={`/movies/${booking.movie_id}`}>{booking.movie_title}</Link>, {booking.language}, {booking.format},{" "}
      {booking.age_rating}
    </dd>
    <dt>Starts</dt>
    <dd>{dateTime(booking.starts_at)}</dd>
    <dt>Where</dt>
    <dd>
      {booking.theatre_name}, {booking.screen_name}
      <br />
      {booking.address}
    </dd>
    {booking.seats.length > 0 && (
      <>
        <dt>Seats</dt>
        <dd>{booking.seats.map((seat) => `${seat.label} ${titleCase(seat.category)}`).join(", ")}</dd>
      </>
    )}
  </dl>
);

/** Every amount was worked out by the backend. */
export const PriceTable = ({ booking }: { booking: Booking }) => (
  <table className="bill">
    <caption className="visually-hidden">Price</caption>
    <tbody>
      <tr>
        <th scope="row">{booking.seats.length ? plural(booking.seats.length, "ticket") : "Tickets"}</th>
        <td>{rupees(booking.ticket_paise)}</td>
      </tr>
      <tr>
        <th scope="row">Convenience fee</th>
        <td>{rupees(booking.fee_paise)}</td>
      </tr>
      <tr>
        <th scope="row">Tax on the fee</th>
        <td>{rupees(booking.tax_paise)}</td>
      </tr>
      <tr className="bill__total">
        <th scope="row">Total</th>
        <td>{rupees(booking.total_paise)}</td>
      </tr>
    </tbody>
  </table>
);
