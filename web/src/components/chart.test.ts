import { expect, test } from "vitest";
import { ticks } from "./chart";

test("chart lines are round numbers that cover the highest value", () => {
  expect(ticks(0)).toEqual([0]);
  expect(ticks(52000)).toEqual([0, 20000, 40000, 60000]);
  expect(ticks(100)).toEqual([0, 25, 50, 75, 100]);
  for (const highest of [1, 7, 38124, 999999]) {
    const lines = ticks(highest);
    expect(lines.at(-1)).toBeGreaterThanOrEqual(highest);
    expect(lines.length).toBeLessThanOrEqual(6);
  }
});
