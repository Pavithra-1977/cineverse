import { expect, test } from "vitest";
import { countdown } from "@/components/Countdown";
import type { MapSeat } from "@/lib/types";
import { eyesAt, hallOf, middleSeat, seatAt } from "./hall3d";
import { applyMessage, describe, hallRows, toggle, withLive } from "./seats";

const seat = (id: string, row: number, column: number): MapSeat => ({
  id,
  row_label: "AB"[row]!,
  number: column + 1,
  row,
  column,
  category: "GOLD",
  state: "AVAILABLE",
});

test("the countdown reads like a clock", () => {
  expect(countdown(300)).toBe("5:00");
  expect(countdown(65)).toBe("1:05");
  expect(countdown(0)).toBe("0:00");
});

test("live changes add up, and a fresh state replaces them", () => {
  const first = applyMessage(null, { type: "state", seats: { a: "BOOKED" } });
  const second = applyMessage(first, { type: "changes", seats: { b: "PROCESSING" } });
  expect(second).toEqual({ a: "BOOKED", b: "PROCESSING" });
  expect(applyMessage(second, { type: "state", seats: {} })).toEqual({});
  expect(applyMessage(second, { type: "reload" })).toBe(second);
});

test("a seat the live state doesn't mention is available", () => {
  const seats = [{ ...seat("a", 0, 0), state: "BOOKED" as const }, seat("b", 0, 1)];
  expect(withLive(seats, null)[0]!.state).toBe("BOOKED");
  expect(withLive(seats, { b: "PROCESSING" }).map((item) => item.state)).toEqual(["AVAILABLE", "PROCESSING"]);
});

test("aisles stay as gaps", () => {
  const rows = hallRows([seat("c", 1, 0), seat("a", 0, 0), seat("b", 0, 2)], 3);
  expect(rows.map((row) => [row.label, row.cells.map((cell) => cell?.id ?? null)])).toEqual([
    ["A", ["a", null, "b"]],
    ["B", ["c", null, null]],
  ]);
});

test("no more than the limit can be chosen, but any can be removed", () => {
  expect(toggle(["a"], "b", 2)).toEqual(["a", "b"]);
  expect(toggle(["a", "b"], "c", 2)).toEqual(["a", "b"]);
  expect(toggle(["a", "b"], "a", 2)).toEqual(["b"]);
});

test("a seat is described by its state, and your own seat never looks taken", () => {
  const prices = { GOLD: 18000 };
  expect(describe(seat("a", 0, 0), false, prices)).toEqual({ free: true, look: "gold", details: "Gold, ₹180, available" });
  const taken = { ...seat("a", 0, 0), state: "PROCESSING" as const };
  expect(describe(taken, false, prices).free).toBe(false);
  expect(describe(taken, true, prices)).toMatchObject({ free: true, look: "selected" });
});

test("the 3D hall matches the 2D map", () => {
  const seats = Array.from({ length: 6 * 9 }, (_, index) => seat(String(index), 0, 0)).map((item, index) => ({
    ...item,
    row: Math.floor(index / 9),
    column: index % 9,
  }));
  const hall = hallOf(seats, 9);
  const [left, , front] = seatAt(hall, { row: 0, column: 0 });
  const [right, , back] = seatAt(hall, { row: 5, column: 8 });
  expect(left).toBeCloseTo(-right);
  expect(front).toBeLessThan(back); // the screen is at 0
  expect(back).toBeLessThan(hall.depth);
  expect(eyesAt(hall, { row: 5, column: 0 })[1]).toBeGreaterThan(eyesAt(hall, { row: 0, column: 0 })[1]);
  expect(middleSeat(hall, seats)).toMatchObject({ row: 3, column: 4 });
});
