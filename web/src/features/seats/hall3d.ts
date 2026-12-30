import type { MapSeat } from "@/lib/types";

/** The hall's measurements in metres. Vendors only give rows and columns, so the rest is typical, not exact. */
const SEAT_WIDTH = 0.62;
const ROW_DEPTH = 1.05;
const STEP = 0.3;
const FRONT_SPACE = 4.5;
const EYE_HEIGHT = 1.15;

export type Point = [x: number, y: number, z: number];

export interface Hall {
  rows: number;
  columns: number;
  width: number;
  /** From the screen, at 0, to the back wall. */
  depth: number;
  screen: { width: number; height: number; middle: Point };
}

export function hallOf(seats: MapSeat[], columns: number): Hall {
  const rows = Math.max(0, ...seats.map((seat) => seat.row)) + 1;
  const width = columns * SEAT_WIDTH + 3.2;
  const screenWidth = Math.min(width - 1.6, 24);
  const height = screenWidth / 2.2;
  return {
    rows,
    columns,
    width,
    depth: FRONT_SPACE + rows * ROW_DEPTH + 0.8,
    screen: { width: screenWidth, height, middle: [0, 1 + height / 2, 0] },
  };
}

/** Where a row's step is: its height, and how far its seats are from the screen. */
export const rowAt = (row: number) => ({ y: row * STEP, z: FRONT_SPACE + (row + 0.5) * ROW_DEPTH });

export const stepSize = { height: STEP, depth: ROW_DEPTH };

/** The point on the floor under a seat. Column 0 is on the left when you face the screen. */
export function seatAt(hall: Hall, seat: Pick<MapSeat, "row" | "column">): Point {
  const { y, z } = rowAt(seat.row);
  return [(seat.column - (hall.columns - 1) / 2) * SEAT_WIDTH, y, z];
}

/** Where someone's eyes are when they sit there. */
export function eyesAt(hall: Hall, seat: Pick<MapSeat, "row" | "column">): Point {
  const [x, y, z] = seatAt(hall, seat);
  return [x, y + EYE_HEIGHT, z];
}

/** The seat nearest the middle, two-thirds of the way back. The view starts there until a seat is chosen. */
export function middleSeat(hall: Hall, seats: MapSeat[]): MapSeat | undefined {
  const far = (seat: MapSeat) =>
    Math.abs(seat.column - (hall.columns - 1) / 2) / hall.columns + Math.abs(seat.row - ((hall.rows - 1) * 2) / 3) / hall.rows;
  return seats.reduce<MapSeat | undefined>((best, seat) => (!best || far(seat) < far(best) ? seat : best), undefined);
}
