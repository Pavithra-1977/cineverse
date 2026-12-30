import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { Link, Navigate, useParams } from "react-router";
import { Countdown } from "@/components/Countdown";
import { FormError } from "@/components/Form";
import { ErrorState, PageLoading } from "@/components/States";
import { ApiError, api, messageOf } from "@/lib/api";
import { rupees } from "@/lib/format";
import type { Booking } from "@/lib/types";
import { BookingFacts, PriceTable } from "./BookingSummary";

export function useBooking(id: string) {
  return useQuery({
    queryKey: ["booking", id],
    queryFn: ({ signal }) => api<Booking>(`/bookings/${id}`, { signal }),
    staleTime: 0,
  });
}

export function CheckoutPage() {
  const { id = "" } = useParams();
  const { data, error, isError, refetch, dataUpdatedAt } = useBooking(id);
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <PageLoading />;
  if (data.status === "CONFIRMED") return <Navigate to={`/bookings/${id}`} replace state={{ justPaid: true }} />;
  if (data.status !== "PENDING")
    return (
      <section className="notice">
        <h1>{data.status === "EXPIRED" ? "Your seats were released" : "This show was cancelled"}</h1>
        <p>
          {data.status === "EXPIRED"
            ? "The time to pay ran out or the seats changed. Nothing was charged."
            : "The theatre cancelled it before you paid. Nothing was charged."}
        </p>
        <Link to={data.status === "EXPIRED" ? `/shows/${data.show_id}/seats` : "/"} className="button">
          {data.status === "EXPIRED" ? "Choose seats again" : "Find another movie"}
        </Link>
      </section>
    );
  return <Payment booking={data} endsAt={dataUpdatedAt + (data.seconds_left ?? 0) * 1000} />;
}

type Outcome = "success" | "failure";

function Payment({ booking, endsAt }: { booking: Booking; endsAt: number }) {
  const client = useQueryClient();
  // Kept until the backend answers, so pressing Pay again after a lost reply can't pay twice.
  const requestKey = useRef<Partial<Record<Outcome, string>>>({});
  const refresh = () => client.invalidateQueries({ queryKey: ["booking", booking.id] });

  const pay = useMutation({
    mutationFn: (outcome: Outcome) => {
      const key = (requestKey.current[outcome] ??= crypto.randomUUID());
      return api<{ paid: boolean; booking: Booking }>(`/bookings/${booking.id}/pay`, {
        method: "POST",
        body: { request_key: key, outcome },
      });
    },
    onSuccess: (result) => {
      requestKey.current = {};
      // Once the booking is confirmed, the page above moves on to the ticket.
      client.setQueryData(["booking", booking.id], result.booking);
      if (!result.paid) return;
      client.invalidateQueries({ queryKey: ["bookings"] });
      client.invalidateQueries({ queryKey: ["browse"] });
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status !== 0) refresh();
    },
  });
  const declined = pay.data && !pay.data.paid;

  return (
    <div className="page checkout">
      <h1>Check and pay</h1>
      <div className="checkout__columns">
        <section aria-label="Booking summary">
          <BookingFacts booking={booking} />
          <Link to={`/shows/${booking.show_id}/seats`}>Back to the seat map</Link>
        </section>
        <section aria-label="Payment" className="checkout__pay">
          <Countdown endsAt={endsAt} onExpire={refresh} />
          <PriceTable booking={booking} />
          <p>
            <strong>This is a simulated payment.</strong> No money moves, and you never enter card details.
          </p>
          <FormError>
            {declined
              ? "The simulated payment failed. Your seats are still held, so you can try again."
              : pay.isError && messageOf(pay.error)}
          </FormError>
          <button type="button" className="button button--wide" disabled={pay.isPending} onClick={() => pay.mutate("success")}>
            {pay.isPending ? "Please wait…" : `Pay ${rupees(booking.total_paise)} (simulated)`}
          </button>
          <button
            type="button"
            className="button button--quiet button--wide"
            disabled={pay.isPending}
            onClick={() => pay.mutate("failure")}
          >
            Try a failed payment
          </button>
        </section>
      </div>
    </div>
  );
}
