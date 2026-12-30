import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useLocation, useParams } from "react-router";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { FormError } from "@/components/Form";
import { ErrorState, PageLoading, Skeleton } from "@/components/States";
import { api, messageOf } from "@/lib/api";
import { dateTime, rupees } from "@/lib/format";
import type { Booking } from "@/lib/types";
import { BookingFacts, PriceTable } from "./BookingSummary";
import { useBooking } from "./CheckoutPage";
import { qrPath } from "./qr";
import { save, ticketImage } from "./ticketImage";

export function BookingPage() {
  const { id = "" } = useParams();
  const { data, error, isError, refetch } = useBooking(id);
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <PageLoading />;
  if (data.status === "PENDING" || data.status === "EXPIRED") return <Navigate to={`/checkout/${id}`} replace />;
  return <Paid booking={data} />;
}

function Paid({ booking }: { booking: Booking }) {
  const client = useQueryClient();
  const justPaid = Boolean((useLocation().state as { justPaid?: boolean } | null)?.justPaid);
  const [asking, setAsking] = useState(false);
  const cancel = useMutation({
    mutationFn: () => api<Booking>(`/bookings/${booking.id}/cancel`, { method: "POST" }),
    onSuccess: (updated) => {
      client.setQueryData(["booking", booking.id], updated);
      client.invalidateQueries({ queryKey: ["bookings"] });
      setAsking(false);
    },
  });
  const cancelled = booking.status === "CANCELLED";
  const over = new Date(booking.ends_at) <= new Date();
  const kept = booking.fee_paise + booking.tax_paise;

  return (
    <div className="page">
      <h1>{cancelled ? "Booking cancelled" : justPaid ? "You're booked" : "Your booking"}</h1>
      {cancelled && (
        <p className="reason" role="status">
          {booking.show_status === "CANCELLED" ? "The theatre cancelled this show." : "You cancelled this booking."}
          {booking.refund_paise !== null && ` Simulated refund: ${rupees(booking.refund_paise)}.`}
        </p>
      )}
      <div className="checkout__columns">
        {!cancelled && <Ticket booking={booking} />}
        <section aria-label="Booking details">
          <dl className="details">
            <dt>Booking ID</dt>
            <dd>
              <strong>{booking.booking_code}</strong>
            </dd>
          </dl>
          <BookingFacts booking={booking} />
          <PriceTable booking={booking} />
          {booking.can_cancel && (
            <>
              <p>You can cancel until {dateTime(booking.cancel_by)}.</p>
              <button type="button" className="button button--quiet" onClick={() => setAsking(true)}>
                Cancel booking
              </button>
            </>
          )}
          {!cancelled && !booking.can_cancel && !over && <p>It's too close to the show to cancel this booking.</p>}
          <p>
            <Link to="/bookings">All my bookings</Link>
          </p>
        </section>
      </div>
      {asking && (
        <ConfirmDialog
          title="Cancel this booking?"
          message={`You'll get a simulated refund of ${rupees(booking.ticket_paise)} for the tickets. The fee and tax of ${rupees(kept)} aren't refunded. This can't be undone.`}
          action="Cancel booking"
          dismiss="Keep it"
          busy={cancel.isPending}
          error={cancel.isError ? messageOf(cancel.error) : undefined}
          onConfirm={() => cancel.mutate()}
          onClose={() => {
            cancel.reset();
            setAsking(false);
          }}
        />
      )}
    </div>
  );
}

function Ticket({ booking }: { booking: Booking }) {
  const ticket = useQuery({
    queryKey: ["booking", booking.id, "ticket"],
    queryFn: ({ signal }) => api<{ qr_text: string }>(`/bookings/${booking.id}/ticket`, { signal }),
  });
  const download = useMutation({
    mutationFn: async (text: string) => save(await ticketImage(booking, text), `cineverse-${booking.booking_code}.png`),
  });
  if (ticket.isError) return <ErrorState error={ticket.error} onRetry={ticket.refetch} />;
  if (!ticket.data) return <Skeleton lines={6} />;
  const { size, path } = qrPath(ticket.data.qr_text);
  return (
    <section className="pass" aria-label="Ticket">
      <svg viewBox={`0 0 ${size} ${size}`} role="img" aria-label="QR code for the theatre to scan" shapeRendering="crispEdges">
        <path d={path} />
      </svg>
      <h2>{booking.movie_title}</h2>
      <p>{dateTime(booking.starts_at)}</p>
      <p className="pass__seats">{booking.seats.map((seat) => seat.label).join(", ")}</p>
      <button type="button" className="button" disabled={download.isPending} onClick={() => download.mutate(ticket.data.qr_text)}>
        <Download size={18} aria-hidden /> Download ticket
      </button>
      <FormError>{download.isError && messageOf(download.error)}</FormError>
    </section>
  );
}
