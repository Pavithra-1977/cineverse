import { type FormEvent, useState } from "react";
import { Link, useParams } from "react-router";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Field, FormError, Saved, Select } from "@/components/Form";
import { ShowTag } from "@/components/ShowTag";
import { ErrorState, Skeleton } from "@/components/States";
import { messageOf } from "@/lib/api";
import { clock, dateTime, dayOf, plural, rupees, timeOf, titleCase, toIso } from "@/lib/format";
import { useVendorChange, useVendorData } from "@/lib/queries";
import type { SeatCategory, ShowDetail } from "@/lib/types";
import { PriceFields, readPrices } from "./PriceFields";

export function ShowPage() {
  const { id } = useParams();
  const { data, error, isError, refetch } = useVendorData<ShowDetail>(`/shows/${id}`);
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={8} />;
  const over = data.status === "CANCELLED" || new Date(data.starts_at) <= new Date();
  return (
    <>
      <div className="detail-head">
        <h1>{data.movie_title}</h1>
        <ShowTag show={data} />
      </div>
      <dl className="details">
        <dt>Starts</dt>
        <dd>{dateTime(data.starts_at)}</dd>
        <dt>Screen free at</dt>
        <dd>{clock(data.ends_at)}</dd>
        <dt>Where</dt>
        <dd>
          <Link to={`/vendor/theatres/${data.theatre_id}`}>{data.theatre_name}</Link>, {data.screen_name}
        </dd>
        <dt>Language</dt>
        <dd>
          {data.language}, {data.format}
        </dd>
        <dt>Sold</dt>
        <dd>
          {data.sold} of {plural(data.seats, "seat")}. <Link to={`/vendor/bookings?show_id=${data.id}`}>See the bookings</Link>
        </dd>
        {over &&
          Object.entries(data.prices).map(([category, price]) => (
            <div key={category} className="details__pair">
              <dt>{titleCase(category)}</dt>
              <dd>{rupees(price)}</dd>
            </div>
          ))}
      </dl>
      {!over && <Controls show={data} />}
    </>
  );
}

function Controls({ show }: { show: ShowDetail }) {
  const path = `/shows/${show.id}`;
  const [cancelling, setCancelling] = useState(false);
  const details = useVendorChange();
  const prices = useVendorChange();
  const sales = useVendorChange();
  const cancel = useVendorChange(() => setCancelling(false));
  const categories = Object.keys(show.prices) as SeatCategory[];
  const isOpen = show.status === "SCHEDULED";

  function saveDetails(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const starts_at = toIso(String(form.get("day")), String(form.get("time")));
    details.mutate({
      path,
      method: "PATCH",
      body: { language: form.get("language"), format: form.get("format"), starts_at },
    });
  }

  function savePrices(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = { prices: readPrices(new FormData(event.currentTarget), categories) };
    prices.mutate({ path: `${path}/prices`, method: "PUT", body });
  }

  return (
    <>
      <h2>Prices</h2>
      <form onSubmit={savePrices} className="form">
        <PriceFields categories={categories} prices={show.prices} />
        <p className="field__note">New prices apply to new bookings only.</p>
        <FormError>{prices.isError && messageOf(prices.error)}</FormError>
        <button type="submit" className="button" disabled={prices.isPending}>
          Save prices
        </button>
        <Saved>{prices.isSuccess && "Prices saved."}</Saved>
      </form>

      <h2>Time and language</h2>
      {show.has_bookings ? (
        <p>People have booked this show, so these can't change. You can cancel it and schedule a new one.</p>
      ) : (
        <form onSubmit={saveDetails} className="form">
          <div className="pair">
            <Field label="Date" name="day" type="date" required defaultValue={dayOf(show.starts_at)} />
            <Field label="Start time" name="time" type="time" required defaultValue={timeOf(show.starts_at)} />
          </div>
          <div className="pair">
            <Select label="Language" name="language" defaultValue={show.language} options={show.movie_languages.map((item) => [item, item])} />
            <Select label="Format" name="format" defaultValue={show.format} options={show.movie_formats.map((item) => [item, item])} />
          </div>
          <FormError>{details.isError && messageOf(details.error)}</FormError>
          <button type="submit" className="button" disabled={details.isPending}>
            Save changes
          </button>
          <Saved>{details.isSuccess && "Changes saved."}</Saved>
        </form>
      )}

      <h2>Sales</h2>
      <p>{isOpen ? "This show is open for booking." : "Booking is closed. Tickets already sold stay valid."}</p>
      <FormError>{sales.isError && messageOf(sales.error)}</FormError>
      <div className="layout-tools">
        <button
          type="button"
          className="button button--quiet button--small"
          disabled={sales.isPending}
          onClick={() => sales.mutate({ path: `${path}/availability`, method: "PATCH", body: { open: !isOpen } })}
        >
          {isOpen ? "Close sales" : "Reopen sales"}
        </button>
        <button type="button" className="button button--quiet button--small" onClick={() => setCancelling(true)}>
          Cancel show
        </button>
      </div>
      {cancelling && (
        <ConfirmDialog
          title="Cancel this show?"
          message={
            show.sold
              ? `Everyone who booked gets a simulated refund (${plural(show.sold, "seat")} sold). This can't be undone.`
              : "Nobody has booked yet. This can't be undone."
          }
          action="Cancel the show"
          busy={cancel.isPending}
          error={cancel.isError ? messageOf(cancel.error) : undefined}
          onConfirm={() => cancel.mutate({ path: `${path}/cancel`, method: "POST" })}
          onClose={() => {
            cancel.reset();
            setCancelling(false);
          }}
        />
      )}
    </>
  );
}
