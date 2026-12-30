import { Trash2 } from "lucide-react";
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";
import { Link, useBlocker, useParams } from "react-router";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Field, FormError, Saved } from "@/components/Form";
import { ErrorState, Skeleton } from "@/components/States";
import { messageOf } from "@/lib/api";
import { plural, titleCase } from "@/lib/format";
import { useVendorChange, useVendorData } from "@/lib/queries";
import type { LayoutRow, ScreenDetail, SeatCategory } from "@/lib/types";
import * as plan from "./layout";

export function LayoutPage() {
  const { id } = useParams();
  const { data, error, isError, refetch } = useVendorData<ScreenDetail>(`/screens/${id}`);
  if (isError) return <ErrorState error={error} onRetry={refetch} />;
  if (!data) return <Skeleton lines={8} />;
  return <Editor key={data.id} screen={data} />;
}

function Editor({ screen }: { screen: ScreenDetail }) {
  const [rows, setRows] = useState<LayoutRow[]>(screen.layout);
  const [changed, setChanged] = useState(false);
  const save = useVendorChange(() => setChanged(false));
  const blocker = useBlocker(changed);
  const problem = plan.layoutProblem(rows);
  const width = rows[0]?.cells.length ?? 0;

  // Also warns before closing or reloading the tab.
  useEffect(() => {
    if (!changed) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [changed]);

  function change(next: LayoutRow[]) {
    save.reset();
    setRows(next);
    setChanged(true);
  }

  return (
    <>
      <p>
        <Link to={`/vendor/theatres/${screen.theatre_id}`}>{screen.theatre_name}</Link>
      </p>
      <h1>{screen.name} seats</h1>
      {screen.locked && (
        <p className="reason">
          This screen has bookings, so its seats can't change. To use a different layout, add a new screen.
        </p>
      )}
      {rows.length === 0 ? (
        <StartForm onStart={(count, columns) => change(plan.newLayout(count, columns))} />
      ) : (
        <>
          {!screen.locked && (
            <p>
              Select a seat to turn it into a gap, or a gap to turn it back. The numbers along the top make a whole aisle.
              With a keyboard, use the arrow keys to move.
            </p>
          )}
          <SeatGrid rows={rows} locked={screen.locked} onChange={change} />
          <p role="status">{plural(plan.countSeats(rows), "seat")} in total</p>
          {!screen.locked && (
            <>
              <div className="layout-tools">
                <button
                  type="button"
                  className="button button--quiet button--small"
                  disabled={rows.length >= plan.MAX_ROWS}
                  onClick={() => {
                    const last = rows[rows.length - 1]!;
                    change(plan.relabel([...rows, { ...last, cells: [...last.cells] }]));
                  }}
                >
                  Add a row at the back
                </button>
                <button
                  type="button"
                  className="button button--quiet button--small"
                  disabled={width >= plan.MAX_COLUMNS}
                  onClick={() => change(plan.setWidth(rows, width + 1))}
                >
                  Add a column
                </button>
                <button
                  type="button"
                  className="button button--quiet button--small"
                  disabled={width <= 1}
                  onClick={() => change(plan.setWidth(rows, width - 1))}
                >
                  Remove the last column
                </button>
              </div>
              <FormError>{problem || (save.isError && messageOf(save.error))}</FormError>
              <button
                type="button"
                className="button"
                disabled={!changed || Boolean(problem) || save.isPending}
                onClick={() => save.mutate({ path: `/screens/${screen.id}/layout`, method: "PUT", body: { rows } })}
              >
                {save.isPending ? "Please wait…" : "Save seats"}
              </button>
              <Saved>{save.isSuccess && !changed && "Seats saved."}</Saved>
            </>
          )}
        </>
      )}
      {blocker.state === "blocked" && (
        <ConfirmDialog
          title="Leave without saving?"
          message="Your seat changes haven't been saved."
          action="Leave"
          busy={false}
          onConfirm={() => blocker.proceed()}
          onClose={() => blocker.reset()}
        />
      )}
    </>
  );
}

function StartForm({ onStart }: { onStart: (rows: number, columns: number) => void }) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onStart(Number(form.get("rows")), Number(form.get("columns")));
  }
  return (
    <>
      <p>Start with a simple block of seats. You can then add aisles and choose seat types for each row.</p>
      <form className="inline-form" onSubmit={submit}>
        <Field label="Rows" name="rows" type="number" min={1} max={plan.MAX_ROWS} defaultValue={8} required />
        <Field label="Seats across" name="columns" type="number" min={1} max={plan.MAX_COLUMNS} defaultValue={13} required />
        <button type="submit" className="button">
          Create seats
        </button>
      </form>
    </>
  );
}

const MOVES: Record<string, [number, number]> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};

function SeatGrid({ rows, locked, onChange }: { rows: LayoutRow[]; locked: boolean; onChange: (rows: LayoutRow[]) => void }) {
  const grid = useRef<HTMLDivElement>(null);
  // Only one seat is a Tab stop. Arrow keys move between the rest.
  const [spot, setSpot] = useState<[number, number]>([0, 0]);
  const width = rows[0]!.cells.length;
  const stop = [Math.min(spot[0], rows.length - 1), Math.min(spot[1], width - 1)];

  function move(event: KeyboardEvent, row: number, column: number) {
    const step = MOVES[event.key];
    if (!step) return;
    event.preventDefault();
    const next = [row + step[0], column + step[1]] as [number, number];
    const target = grid.current?.querySelector<HTMLElement>(`[data-spot="${next}"]`);
    if (target) {
      setSpot(next);
      target.focus();
    }
  }

  const setCategory = (at: number, category: SeatCategory) =>
    onChange(rows.map((row, index) => (index === at ? { ...row, category } : row)));

  return (
    <div className="hall" ref={grid}>
      <div className="hall__inner">
        <p className="hall__screen">Screen</p>
        {!locked && (
          <div className="hall__row">
            <span className="hall__label" />
            {rows[0]!.cells.map((_, column) => (
              <button
                key={column}
                type="button"
                className="seat seat--column"
                aria-label={`Switch column ${column + 1} between seats and aisle`}
                onClick={() => onChange(plan.toggleColumn(rows, column))}
              >
                {column + 1}
              </button>
            ))}
          </div>
        )}
        {rows.map((row, at) => {
          let number = 0;
          return (
            <div key={at} className="hall__row" role="group" aria-label={`Row ${row.label}, ${titleCase(row.category)}`}>
              <span className="hall__label">{row.label}</span>
              {row.cells.map((isSeat, column) => {
                if (isSeat) number += 1;
                return (
                  <button
                    key={column}
                    type="button"
                    data-spot={`${at},${column}`}
                    tabIndex={stop[0] === at && stop[1] === column ? 0 : -1}
                    aria-disabled={locked}
                    aria-label={isSeat ? `Row ${row.label}, seat ${number}` : `Row ${row.label}, column ${column + 1}, gap`}
                    className={isSeat ? `seat seat--${row.category.toLowerCase()}` : "seat seat--gap"}
                    onKeyDown={(event) => move(event, at, column)}
                    onClick={() => {
                      setSpot([at, column]);
                      if (!locked) onChange(plan.toggleSeat(rows, at, column));
                    }}
                  >
                    {isSeat && number}
                  </button>
                );
              })}
              <select
                aria-label={`Seat type for row ${row.label}`}
                value={row.category}
                disabled={locked}
                onChange={(event) => setCategory(at, event.target.value as SeatCategory)}
              >
                {plan.CATEGORIES.map((category) => (
                  <option key={category} value={category}>
                    {titleCase(category)}
                  </option>
                ))}
              </select>
              {!locked && (
                <button
                  type="button"
                  className="button button--quiet hall__remove"
                  aria-label={`Remove row ${row.label}`}
                  disabled={rows.length === 1}
                  onClick={() => onChange(plan.relabel(rows.filter((_, index) => index !== at)))}
                >
                  <Trash2 size={18} aria-hidden />
                </button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
