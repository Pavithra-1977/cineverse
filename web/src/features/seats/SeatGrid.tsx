import { type KeyboardEvent, useRef, useState } from "react";
import { rupees, titleCase } from "@/lib/format";
import type { MapSeat, Prices, SeatCategory } from "@/lib/types";
import { hallRows } from "./seats";

const STEPS: Record<string, [number, number]> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};

interface Props {
  seats: MapSeat[];
  columns: number;
  prices: Prices;
  chosen: Set<string>;
  /** True while seats are held or can't be sold, so the map is only for looking. */
  locked: boolean;
  onToggle: (seat: MapSeat) => void;
}

export function SeatGrid({ seats, columns, prices, chosen, locked, onToggle }: Props) {
  const grid = useRef<HTMLDivElement>(null);
  const rows = hallRows(seats, columns);
  // Only one seat is a Tab stop. Arrow keys move between the rest, stepping over aisles.
  const [stop, setStop] = useState("");
  const stopId = seats.some((seat) => seat.id === stop) ? stop : seats[0]?.id;

  function move(event: KeyboardEvent, seat: MapSeat) {
    const step = STEPS[event.key];
    if (!step) return;
    event.preventDefault();
    let index = rows.findIndex((row) => row.at === seat.row) + step[0];
    let column = seat.column + step[1];
    while (rows[index] && column >= 0 && column < columns) {
      const next = rows[index]!.cells[column];
      if (next) {
        setStop(next.id);
        grid.current?.querySelector<HTMLElement>(`[data-seat="${next.id}"]`)?.focus();
        return;
      }
      index += step[0];
      column += step[1];
    }
  }

  return (
    <div className="hall hall--choose" ref={grid}>
      <div className="hall__inner">
        <p className="hall__screen">Screen</p>
        {rows.map((row) => (
          <div key={row.at} className="hall__row" role="group" aria-label={`Row ${row.label}, ${titleCase(row.category)}`}>
            <span className="hall__label" aria-hidden>
              {row.label}
            </span>
            {row.cells.map((seat, column) => {
              if (!seat) return <span key={column} className="hall__gap" />;
              const mine = chosen.has(seat.id);
              const free = mine || seat.state === "AVAILABLE";
              const look = mine ? "selected" : free ? seat.category.toLowerCase() : seat.state.toLowerCase();
              const state = mine ? "selected" : free ? "available" : seat.state === "BOOKED" ? "booked" : "being booked";
              return (
                <button
                  key={column}
                  type="button"
                  data-seat={seat.id}
                  tabIndex={seat.id === stopId ? 0 : -1}
                  className={`seat seat--${look}`}
                  aria-pressed={mine}
                  aria-disabled={locked || !free}
                  aria-label={`Row ${row.label}, seat ${seat.number}, ${titleCase(seat.category)}, ${rupees(prices[seat.category]!)}, ${state}`}
                  onKeyDown={(event) => move(event, seat)}
                  onClick={() => {
                    setStop(seat.id);
                    if (!locked && free) onToggle(seat);
                  }}
                >
                  {seat.number}
                </button>
              );
            })}
            <span className="hall__label" aria-hidden>
              {row.label}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export const Legend = ({ prices }: { prices: Prices }) => (
  <ul className="legend">
    {(Object.entries(prices) as [SeatCategory, number][]).map(([category, price]) => (
      <li key={category}>
        <span className={`seat seat--${category.toLowerCase()}`} aria-hidden />
        {titleCase(category)} <strong>{rupees(price)}</strong>
      </li>
    ))}
    {(["Selected", "Processing", "Booked"] as const).map((name) => (
      <li key={name}>
        <span className={`seat seat--${name.toLowerCase()}`} aria-hidden />
        {name}
      </li>
    ))}
  </ul>
);
