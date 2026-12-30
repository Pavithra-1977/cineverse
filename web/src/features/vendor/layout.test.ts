import { expect, test } from "vitest";
import * as plan from "./layout";

test("rows are lettered A to Z, then AA", () => {
  expect([0, 25, 26, 51, 52].map(plan.rowLabel)).toEqual(["A", "Z", "AA", "AZ", "BA"]);
});

test("a new layout has one aisle and a recliner row at the back", () => {
  const rows = plan.newLayout(5, 9);
  expect(plan.countSeats(rows)).toBe(40);
  expect(rows.map((row) => row.category)).toEqual(["SILVER", "SILVER", "GOLD", "GOLD", "RECLINER"]);
});

test("columns switch together, and an empty row is reported", () => {
  const rows = plan.newLayout(2, 2);
  const aisle = plan.toggleColumn(plan.toggleSeat(rows, 0, 0), 0);
  expect(aisle.map((row) => row.cells)).toEqual([
    [false, true],
    [false, true],
  ]);
  expect(plan.countSeats(plan.toggleColumn(aisle, 0))).toBe(4);
  expect(plan.layoutProblem(plan.toggleSeat(aisle, 1, 1))).toContain("Row B has no seats");
});
