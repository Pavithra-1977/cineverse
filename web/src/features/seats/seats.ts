import type { LiveMessage, MapSeat, SeatState } from "@/lib/types";

export type LiveStates = Record<string, SeatState>;

export const seatLabel = (seat: Pick<MapSeat, "row_label" | "number">) => `${seat.row_label}${seat.number}`;

/** Adds one live message to what we already know. */
export function applyMessage(known: LiveStates | null, message: LiveMessage): LiveStates | null {
  if (message.type === "state") return message.seats;
  if (message.type === "changes") return { ...known, ...message.seats };
  return known;
}

/** Live news wins over the state the page was loaded with. */
export const withLive = (seats: MapSeat[], live: LiveStates | null): MapSeat[] =>
  live ? seats.map((seat) => ({ ...seat, state: live[seat.id] ?? "AVAILABLE" })) : seats;

/** Groups seats into rows, with null wherever the hall has a gap. */
export function hallRows(seats: MapSeat[], columns: number) {
  const rows = new Map<number, { label: string; category: MapSeat["category"]; cells: (MapSeat | null)[] }>();
  for (const seat of seats) {
    let row = rows.get(seat.row);
    if (!row) {
      row = { label: seat.row_label, category: seat.category, cells: Array.from({ length: columns }, () => null) };
      rows.set(seat.row, row);
    }
    row.cells[seat.column] = seat;
  }
  return [...rows.entries()].sort(([a], [b]) => a - b).map(([at, row]) => ({ at, ...row }));
}

/** Adds or removes a seat, up to the limit. */
export function toggle(chosen: string[], id: string, limit: number): string[] {
  if (chosen.includes(id)) return chosen.filter((item) => item !== id);
  return chosen.length < limit ? [...chosen, id] : chosen;
}
