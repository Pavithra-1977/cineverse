import { type KeyboardEvent, useState } from "react";
import { plural, rupees, shortDay } from "@/lib/format";
import type { DaySales } from "@/lib/types";
import { ticks } from "./chart";

const compact = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", notation: "compact" });

/** Revenue as one column a day. Point at a column, or use the arrow keys, to read a day. */
export function DayChart({ days }: { days: DaySales[] }) {
  const [active, setActive] = useState<number | null>(null);
  const lines = ticks(Math.max(...days.map((day) => day.revenue_paise)));
  const top = lines.at(-1) || 1;
  const shown = active === null ? null : days[active];

  function move(event: KeyboardEvent) {
    const from = active ?? days.length - 1;
    const to = {
      ArrowLeft: active === null ? from : Math.max(0, from - 1),
      ArrowRight: Math.min(days.length - 1, from + 1),
      Home: 0,
      End: days.length - 1,
    }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    setActive(to);
  }

  return (
    <figure className="chart">
      <figcaption>Ticket revenue by day</figcaption>
      <p className="chart__readout" role="status">
        {shown ? (
          <>
            <strong>{rupees(shown.revenue_paise)}</strong> {shortDay(shown.day)}, {plural(shown.tickets, "ticket")} in{" "}
            {plural(shown.bookings, "booking")}
          </>
        ) : (
          "Point at a day, or use the arrow keys, to see its figures."
        )}
      </p>
      <div className="chart__area">
        <div className="chart__lines" aria-hidden>
          {lines.map((line) => (
            <span key={line} style={{ bottom: `${(line / top) * 100}%` }}>
              {compact.format(line / 100)}
            </span>
          ))}
        </div>
        <div
          className="chart__days"
          role="group"
          aria-label="Ticket revenue by day. Use the arrow keys to read each day."
          tabIndex={0}
          onKeyDown={move}
          onFocus={() => setActive((current) => current ?? days.length - 1)}
          onBlur={() => setActive(null)}
          onPointerLeave={() => setActive(null)}
        >
          {days.map((day, index) => (
            <div
              key={day.day}
              className={index === active ? "chart__day chart__day--active" : "chart__day"}
              onPointerEnter={() => setActive(index)}
              onPointerDown={() => setActive(index)}
            >
              <span style={{ height: `${(day.revenue_paise / top) * 100}%` }} />
            </div>
          ))}
        </div>
      </div>
      <p className="chart__ends" aria-hidden>
        <span>{shortDay(days[0]!.day)}</span>
        <span>{shortDay(days.at(-1)!.day)}</span>
      </p>
      <details>
        <summary>Show as a table</summary>
        <div className="table-wrap chart__table" tabIndex={0} role="region" aria-label="Sales by day">
          <table>
            <thead>
              <tr>
                <th>Day</th>
                <th>Bookings</th>
                <th>Tickets</th>
                <th>Revenue</th>
              </tr>
            </thead>
            <tbody>
              {days.toReversed().map((day) => (
                <tr key={day.day}>
                  <td>{shortDay(day.day)}</td>
                  <td>{day.bookings}</td>
                  <td>{day.tickets}</td>
                  <td>{rupees(day.revenue_paise)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
