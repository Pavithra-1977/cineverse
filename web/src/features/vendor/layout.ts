import type { LayoutRow, SeatCategory } from "@/lib/types";

export const CATEGORIES: SeatCategory[] = ["SILVER", "GOLD", "PLATINUM", "RECLINER"];
export const MAX_ROWS = 40;
export const MAX_COLUMNS = 60;

/** 0 is A, 25 is Z, 26 is AA. */
export function rowLabel(index: number): string {
  const last = String.fromCharCode(65 + (index % 26));
  return index < 26 ? last : rowLabel(Math.floor(index / 26) - 1) + last;
}

/** A starting point: Silver at the front, Recliner in the last row, and one aisle. */
export function newLayout(rows: number, columns: number): LayoutRow[] {
  const aisle = columns >= 8 ? Math.floor(columns / 2) : -1;
  return Array.from({ length: rows }, (_, index) => {
    const depth = index / rows;
    const category = index === rows - 1 && rows > 3 ? "RECLINER" : depth < 0.3 ? "SILVER" : depth < 0.65 ? "GOLD" : "PLATINUM";
    return { label: rowLabel(index), category, cells: Array.from({ length: columns }, (_, column) => column !== aisle) };
  });
}

/** Labels always run in order from the screen, so adding or removing a row renames the rest. */
export const relabel = (rows: LayoutRow[]) => rows.map((row, index) => ({ ...row, label: rowLabel(index) }));

export const toggleSeat = (rows: LayoutRow[], row: number, column: number) =>
  rows.map((item, index) =>
    index === row ? { ...item, cells: item.cells.map((seat, at) => (at === column ? !seat : seat)) } : item,
  );

/** Turns a whole column into an aisle, or back into seats when it is all gaps. */
export function toggleColumn(rows: LayoutRow[], column: number): LayoutRow[] {
  const makeSeats = rows.every((row) => !row.cells[column]);
  return rows.map((row) => ({ ...row, cells: row.cells.map((seat, at) => (at === column ? makeSeats : seat)) }));
}

export const setWidth = (rows: LayoutRow[], width: number) =>
  rows.map((row) => ({ ...row, cells: Array.from({ length: width }, (_, at) => row.cells[at] ?? true) }));

export const countSeats = (rows: LayoutRow[]) => rows.reduce((sum, row) => sum + row.cells.filter(Boolean).length, 0);

export function layoutProblem(rows: LayoutRow[]): string {
  const empty = rows.find((row) => !row.cells.some(Boolean));
  return empty ? `Row ${empty.label} has no seats. Add a seat or remove the row.` : "";
}
