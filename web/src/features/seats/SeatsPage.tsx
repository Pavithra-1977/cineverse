import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";
import { FormError, Select } from "@/components/Form";
import { ErrorState, PageLoading } from "@/components/States";
import { api, messageOf } from "@/lib/api";
import { dateTime, plural, rupees, titleCase } from "@/lib/format";
import { useMe } from "@/lib/queries";
import type { BestSeats, Booking, Hold, MapSeat, SeatCategory, SeatMapData } from "@/lib/types";
import { usePicks } from "@/stores/picks";
import { useSession } from "@/stores/session";
import { HoldPanel } from "./HoldPanel";
import { Legend } from "./SeatGrid";
import { SeatViews } from "./SeatViews";
import { seatLabel, toggle, withLive } from "./seats";
import { useLiveSeats } from "./useLiveSeats";

/** A hold as it arrived, with the moment it ends by this computer's own clock. */
export interface TimedHold extends Hold {
  endsAt: number;
}

const timed = (hold: Hold | null): TimedHold | null =>
  hold && { ...hold, endsAt: Date.now() + hold.seconds_left * 1000 };

const holdLength = (seconds: number) =>
  seconds < 60 ? plural(seconds, "second") : plural(Math.round(seconds / 60), "minute");

const NO_SEATS: string[] = [];

export function SeatsPage() {
  const { id = "" } = useParams();
  const map = useQuery({
    queryKey: ["seats", id],
    queryFn: ({ signal }) => api<SeatMapData>(`/shows/${id}/seats`, { signal }),
    staleTime: 0,
  });
  if (map.isError) return <ErrorState error={map.error} onRetry={map.refetch} />;
  if (!map.data) return <PageLoading />;
  return <Chooser key={id} show={map.data} />;
}

function Chooser({ show }: { show: SeatMapData }) {
  const id = show.show_id;
  const client = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const userId = useSession((state) => state.userId);
  const me = useMe();
  const isCustomer = !me.data || me.data.role === "USER";
  const [news, setNews] = useState("");
  const [why, setWhy] = useState("");

  const holdKey = ["hold", userId, id];
  const mine = useQuery({
    queryKey: holdKey,
    queryFn: async ({ signal }) => timed(await api<Hold | null>(`/shows/${id}/holds/mine`, { signal })),
    enabled: Boolean(userId) && me.data?.role === "USER",
    staleTime: 0,
  });
  const hold = mine.data ?? null;

  const live = useLiveSeats(id, () => {
    client.invalidateQueries({ queryKey: ["seats", id] });
    client.invalidateQueries({ queryKey: ["hold"] });
  });
  const seats = withLive(show.seats, live.states);
  const byId = new Map(seats.map((seat) => [seat.id, seat]));

  const picks = usePicks((state) => (state.showId === id ? state.seatIds : NO_SEATS));
  const pick = usePicks((state) => state.pick);

  const take = useMutation({
    mutationFn: (seatIds: string[]) =>
      api<Hold>(`/shows/${id}/holds`, { method: "POST", body: { seat_ids: seatIds } }),
    onSuccess: (result) => {
      client.setQueryData(holdKey, timed(result));
      pick(id, []);
      setNews("");
    },
    onError: () => client.invalidateQueries({ queryKey: ["seats", id] }),
  });
  const release = useMutation({
    mutationFn: () => api(`/shows/${id}/holds/mine`, { method: "DELETE" }),
    onSuccess: () => {
      const freed = hold?.seats.map((seat) => seat.id) ?? [];
      // Shown as free straight away, without waiting for the live message.
      live.setStates((known) => known && { ...known, ...Object.fromEntries(freed.map((seat) => [seat, "AVAILABLE"])) });
      client.setQueryData(holdKey, null);
      pick(id, freed);
      setNews("Your seats are released. Change your choice, then hold them again.");
    },
  });

  const book = useMutation({
    mutationFn: () => api<Booking>("/bookings", { method: "POST", body: { show_id: id } }),
    onSuccess: (booking) => {
      client.setQueryData(["booking", booking.id], booking);
      navigate(`/checkout/${booking.id}`);
    },
    onError: () => client.invalidateQueries({ queryKey: holdKey }),
  });

  // Someone else took a seat this person had chosen but not held.
  const busy = take.isPending || release.isPending || mine.isFetching;
  const lost = busy || hold ? [] : picks.filter((seat) => byId.get(seat)?.state !== "AVAILABLE");
  const lostKey = lost.join();
  useEffect(() => {
    if (!lostKey) return;
    const gone = lostKey.split(",");
    const names = gone.map((seat) => byId.get(seat)).filter((seat): seat is MapSeat => Boolean(seat)).map(seatLabel);
    pick(id, picks.filter((seat) => !gone.includes(seat)));
    if (names.length) setNews(`${names.join(", ")} ${names.length === 1 ? "was" : "were"} just taken by someone else.`);
    // Runs once for each new set of lost seats.
  }, [lostKey]);

  function choose(next: string[], message = "") {
    take.reset();
    setNews(message);
    setWhy("");
    pick(id, next);
  }

  function acceptSuggestion(best: BestSeats) {
    choose(best.seat_ids);
    setWhy(best.reason);
    const first = document.querySelector(`[data-seat="${best.seat_ids[0]}"]`);
    first?.scrollIntoView({ block: "nearest", inline: "center" });
  }

  function chooseSeat(seat: MapSeat) {
    const next = toggle(picks, seat.id, show.max_seats);
    choose(next, next === picks ? `You can choose up to ${show.max_seats} seats.` : "");
  }

  function holdSeats() {
    if (userId) take.mutate(picks);
    else navigate("/login", { state: { from: location.pathname } });
  }

  function expired() {
    client.setQueryData(holdKey, null);
    client.invalidateQueries({ queryKey: holdKey });
    setNews("Your time ran out, so the seats were released. Please choose again.");
  }

  const chosen = picks.map((seat) => byId.get(seat)).filter((seat): seat is MapSeat => Boolean(seat));
  const total = chosen.reduce((sum, seat) => sum + show.prices[seat.category]!, 0);
  const canChoose = show.open && isCustomer && !hold;

  return (
    <div className="page seats-page">
      <h1>Choose your seats</h1>
      <p>
        <Link to={`/shows/${id}`}>{show.movie_title}</Link>, {show.language}, {show.format}
        <br />
        {show.theatre_name}, {show.screen_name}, {dateTime(show.starts_at)}
      </p>
      {!show.open && <p className="reason">Ticket sales for this show are closed.</p>}
      {show.open && !isCustomer && (
        <p className="reason">Only customer accounts can book seats. You can still look at the map.</p>
      )}
      {!live.connected && (
        <p className="reason" role="status">
          Live updates are reconnecting. A seat that looks free may already be taken, and we check again when you hold it.
        </p>
      )}
      {canChoose && <Suggest show={show} onSuggest={acceptSuggestion} />}
      {canChoose && <p role="status">{why}</p>}
      <SeatViews
        title={show.movie_title}
        seats={seats}
        columns={show.columns}
        prices={show.prices}
        chosen={new Set(hold ? hold.seats.map((seat) => seat.id) : picks)}
        locked={!canChoose || take.isPending}
        onToggle={chooseSeat}
      />
      <Legend prices={show.prices} />
      <section className={hold || chosen.length ? "seat-bar seat-bar--stuck" : "seat-bar"} aria-label="Your seats">
        <p role="status" className="seat-bar__news">
          {news}
        </p>
        <FormError>{(take.isError && messageOf(take.error)) || (release.isError && messageOf(release.error)) || (book.isError && messageOf(book.error))}</FormError>
        {hold ? (
          <HoldPanel
            key={hold.endsAt}
            hold={hold}
            busy={release.isPending || book.isPending}
            onContinue={() => book.mutate()}
            onRelease={() => release.mutate()}
            onExpire={expired}
          />
        ) : (
          canChoose && (
            <div className="seat-bar__row">
              <div>
                {chosen.length ? (
                  <>
                    <strong>
                      {plural(chosen.length, "seat")}: {chosen.map(seatLabel).join(", ")}
                    </strong>
                    <span className="price">{rupees(total)}</span>
                  </>
                ) : (
                  <span>Select seats on the map, or let us suggest some.</span>
                )}
              </div>
              <button type="button" className="button" disabled={!chosen.length || take.isPending} onClick={holdSeats}>
                {take.isPending
                  ? "Please wait…"
                  : userId
                    ? `Hold for ${holdLength(show.hold_seconds)}`
                    : "Log in to hold these seats"}
              </button>
            </div>
          )
        )}
      </section>
    </div>
  );
}

function Suggest({ show, onSuggest }: { show: SeatMapData; onSuggest: (best: BestSeats) => void }) {
  const best = useMutation({
    mutationFn: (query: string) => api<BestSeats>(`/shows/${show.show_id}/best-seats?${query}`),
    onSuccess: onSuggest,
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const query = new URLSearchParams({ count: String(form.get("count")) });
    if (form.get("category")) query.set("category", String(form.get("category")));
    best.mutate(query.toString());
  }

  return (
    <form className="inline-form" onSubmit={submit}>
      <Select
        label="How many seats?"
        name="count"
        defaultValue="2"
        options={Array.from({ length: show.max_seats }, (_, index) => [String(index + 1), String(index + 1)] as const)}
      />
      <Select
        label="Seat type"
        name="category"
        prompt="Any type"
        options={(Object.keys(show.prices) as SeatCategory[]).map((category) => [category, titleCase(category)] as const)}
      />
      <button type="submit" className="button button--quiet" disabled={best.isPending}>
        Suggest the best seats
      </button>
      <FormError>{best.isError && messageOf(best.error)}</FormError>
    </form>
  );
}
