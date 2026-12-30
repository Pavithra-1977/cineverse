import { Link } from "react-router";
import { clock, dayOf, plural, rupees, shortDay } from "@/lib/format";
import type { ShowTime } from "@/lib/types";

export function DatePicker({ dates, on, onPick }: { dates: string[]; on: string | null; onPick: (day: string) => void }) {
  const today = dayOf(new Date());
  return (
    <div className="dates" role="group" aria-label="Date">
      {dates.map((day) => (
        <button key={day} type="button" aria-pressed={day === on} onClick={() => onPick(day)}>
          {day === today ? "Today" : shortDay(day)}
        </button>
      ))}
    </div>
  );
}

export function seatsLeft(show: Pick<ShowTime, "open" | "available" | "seats">): string {
  if (show.available === 0) return "Sold out";
  if (!show.open) return "Sales closed";
  return show.available / show.seats <= 0.2 ? `Only ${show.available} left` : plural(show.available, "seat");
}

export const ShowTimes = ({ shows }: { shows: ShowTime[] }) => (
  <ul className="times">
    {shows.map((show) => (
      <li key={show.id}>
        <Link to={`/shows/${show.id}`} className={show.open && show.available ? "time" : "time time--off"}>
          <strong>{clock(show.starts_at)}</strong>
          <span>
            {show.language}, {show.format}
          </span>
          <span>{show.screen_name}</span>
          <span>
            From {rupees(show.from_paise)} · {seatsLeft(show)}
          </span>
        </Link>
      </li>
    ))}
  </ul>
);
