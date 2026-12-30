import { plural, rupees, titleCase } from "@/lib/format";
import type { Analytics, NamedSales } from "@/lib/types";
import { DayChart } from "./DayChart";
import { Numbers } from "./Numbers";

export const PERIODS: [value: string, label: string][] = [
  ["7", "Last 7 days"],
  ["30", "Last 30 days"],
  ["90", "Last 90 days"],
];

export const PeriodButtons = ({ days, onChange }: { days: string; onChange: (days: string) => void }) => (
  <div className="dates" role="group" aria-label="Period">
    {PERIODS.map(([value, label]) => (
      <button key={value} type="button" aria-pressed={days === value} onClick={() => onChange(value)}>
        {label}
      </button>
    ))}
  </div>
);

/** Every figure comes from the same confirmed bookings, so the parts always add up to the totals. */
export function SalesReport({ data, busy }: { data: Analytics; busy: boolean }) {
  return (
    <div className={busy ? "sales sales--busy" : "sales"} aria-busy={busy}>
      <Numbers
        items={[
          ["Ticket revenue", rupees(data.revenue_paise)],
          ["Tickets sold", data.tickets],
          ["Bookings", data.bookings],
          ["Cancelled bookings", data.cancelled],
        ]}
      />
      <DayChart days={data.days} />
      <div className="sales__parts">
        <Shares title="Movies" items={data.movies} />
        <Shares title="Theatres" items={data.theatres} />
        <Shares title="Seat types" items={data.categories.map((item) => ({ ...item, name: titleCase(item.name) }))} />
      </div>
      <p className="field__note">
        Revenue is the ticket price of confirmed bookings, on the day they were paid. It leaves out the convenience fee,
        tax and cancelled bookings.
      </p>
    </div>
  );
}

const MOST = 8;

function Shares({ title, items }: { title: string; items: NamedSales[] }) {
  const highest = Math.max(1, ...items.map((item) => item.revenue_paise));
  return (
    <section>
      <h2>{title}</h2>
      {items.length === 0 && <p>No sales in this period.</p>}
      <ol className="shares">
        {items.slice(0, MOST).map((item, index) => (
          <li key={index}>
            <span>{item.name}</span>
            <strong>{rupees(item.revenue_paise)}</strong>
            <span className="shares__bar" aria-hidden>
              <span style={{ width: `${(item.revenue_paise / highest) * 100}%` }} />
            </span>
            <small>{plural(item.tickets, "ticket")}</small>
          </li>
        ))}
      </ol>
      {items.length > MOST && <p>And {items.length - MOST} more with lower sales.</p>}
    </section>
  );
}
