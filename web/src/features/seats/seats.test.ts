import { expect, test } from "vitest";
import { countdown } from "@/components/Countdown";
import type { MapSeat } from "@/lib/types";
import { applyMessage, hallRows, toggle, withLive } from "./seats";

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
