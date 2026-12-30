import { type FormEvent, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Field, FormError, Select, Submit } from "@/components/Form";
import { EmptyState, ErrorState, Skeleton } from "@/components/States";
import { ApiError, messageOf } from "@/lib/api";
import { clock, dayOf, toIso } from "@/lib/format";
import { useVendorChange, useVendorData } from "@/lib/queries";
import type { Theatre, TheatreSummary } from "@/lib/types";
import { PriceFields, readPrices } from "./PriceFields";

const CLEANING_MINUTES = 15;

export function AddShowPage() {
  const [params, setParams] = useSearchParams();
  const theatres = useVendorData<TheatreSummary[]>("/theatres");
  const open = theatres.data?.filter((theatre) => theatre.is_active) ?? [];
  const chosen = open.find((theatre) => theatre.id === params.get("theatre"))?.id ?? (open.length === 1 ? open[0]!.id : "");
  const theatre = useVendorData<Theatre>(`/theatres/${chosen}`, Boolean(chosen));

  if (theatres.isError) return <ErrorState error={theatres.error} onRetry={theatres.refetch} />;
  if (!theatres.data) return <Skeleton lines={6} />;
  return (
    <>
      <h1>Schedule a show</h1>
      {open.length === 0 ? (
        <EmptyState title="You need an open theatre first">
          <Link to="/vendor/theatres">Go to your theatres</Link>
        </EmptyState>
      ) : (
        <>
          <div className="form">
            <Select
              label="Theatre"
              prompt="Choose a theatre"
              options={open.map((item) => [item.id, `${item.name}, ${item.city}`])}
              value={chosen}
              onChange={(event) => setParams({ theatre: event.target.value }, { replace: true })}
            />
          </div>
          {theatre.isError && <ErrorState error={theatre.error} onRetry={theatre.refetch} />}
          {chosen && theatre.isPending && <Skeleton lines={6} />}
          {theatre.data && <ShowForm key={theatre.data.id} theatre={theatre.data} />}
        </>
      )}
    </>
  );
}

function ShowForm({ theatre }: { theatre: Theatre }) {
  const navigate = useNavigate();
  const screens = theatre.screens.filter((screen) => screen.seat_count > 0);
  const [screenId, setScreenId] = useState(screens.length === 1 ? screens[0]!.id : "");
  const [movieId, setMovieId] = useState(theatre.movies.length === 1 ? theatre.movies[0]!.id : "");
  const [day, setDay] = useState("");
  const [time, setTime] = useState("");
  const add = useVendorChange<{ ids: string[] }>(({ ids }) =>
    navigate(ids.length === 1 ? `/vendor/shows/${ids[0]}` : `/vendor/shows?theatre_id=${theatre.id}`),
  );
  const fields = add.error instanceof ApiError ? add.error.fields : {};
  const screen = screens.find((item) => item.id === screenId);
  const movie = theatre.movies.find((item) => item.id === movieId);

  if (!screens.length || !theatre.movies.length) {
    return (
      <EmptyState title={screens.length ? "Add a movie to this theatre first" : "This theatre needs a screen with seats first"}>
        <Link to={`/vendor/theatres/${theatre.id}`}>Set up {theatre.name}</Link>
      </EmptyState>
    );
  }

  const ends =
    movie && day && time
      ? clock(new Date(Date.parse(toIso(day, time)) + (movie.duration_min + CLEANING_MINUTES) * 60_000))
      : "";
  const today = dayOf(new Date());

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    add.mutate({
      path: "/shows",
      method: "POST",
      body: {
        screen_id: screenId,
        movie_id: movieId,
        language: form.get("language"),
        format: form.get("format"),
        starts_at: toIso(day, time),
        days: Number(form.get("days")),
        prices: readPrices(form, screen?.categories ?? []),
      },
    });
  }

  return (
    <form onSubmit={submit} className="form">
      <Select
        label="Screen"
        prompt="Choose a screen"
        required
        value={screenId}
        options={screens.map((item) => [item.id, `${item.name}, ${item.seat_count} seats`])}
        onChange={(event) => setScreenId(event.target.value)}
      />
      <Select
        label="Movie"
        prompt="Choose a movie"
        required
        value={movieId}
        options={theatre.movies.map((item) => [item.id, item.title])}
        onChange={(event) => setMovieId(event.target.value)}
      />
      {movie && (
        <div className="pair" key={movie.id}>
          <Select label="Language" name="language" options={movie.languages.map((item) => [item, item])} />
          <Select label="Format" name="format" options={movie.formats.map((item) => [item, item])} />
        </div>
      )}
      <div className="pair">
        <Field
          label="Date"
          type="date"
          required
          min={movie && movie.release_date > today ? movie.release_date : today}
          value={day}
          error={fields.starts_at}
          onChange={(event) => setDay(event.target.value)}
        />
        <Field label="Start time" type="time" required value={time} onChange={(event) => setTime(event.target.value)} />
      </div>
      <p className="field__note">
        {ends ? `The screen is free again at ${ends}, after 15 minutes for cleaning.` : "Times are Indian time."}
      </p>
      <Select
        label="Repeat"
        name="days"
        options={Array.from({ length: 14 }, (_, index) => [
          String(index + 1),
          index ? `Same time for ${index + 1} days in a row` : "Just this once",
        ])}
      />
      {screen && <PriceFields key={screen.id} categories={screen.categories} />}
      <FormError>{add.isError && messageOf(add.error)}</FormError>
      <Submit busy={add.isPending}>Publish show</Submit>
    </form>
  );
}
