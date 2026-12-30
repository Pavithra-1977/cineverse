import { expect, test } from "vitest";
import { dateTime, dayOf, duration, fileSize, rupees, shortDay, timeOf, toIso, toPaise, videoId } from "./format";

test("paise are shown as rupees with Indian grouping", () => {
  expect(rupees(12000)).toBe("₹120");
  expect(rupees(12050)).toBe("₹120.50");
  expect(rupees(12345600)).toBe("₹1,23,456");
});

test("times are shown in Indian time wherever the browser is", () => {
  expect(dateTime("2030-01-01T20:00:00Z")).toMatch(/2 Jan 2030.*1:30/);
});

test("file sizes are readable", () => {
  expect(fileSize(900)).toBe("900 B");
  expect(fileSize(2_621_440)).toBe("2.5 MB");
});

test("typed Indian times survive the trip to the backend and back", () => {
  const iso = new Date(toIso("2030-01-31", "00:15")).toISOString();
  expect(iso).toBe("2030-01-30T18:45:00.000Z");
  expect([dayOf(iso), timeOf(iso)]).toEqual(["2030-01-31", "00:15"]);
});

test("rupees become whole paise", () => {
  expect(["120", "180.50", "19.99", "1.15"].map(toPaise)).toEqual([12000, 18050, 1999, 115]);
});

test("running times, days and video links are read correctly", () => {
  expect([45, 120, 138].map(duration)).toEqual(["45 min", "2 h", "2 h 18 min"]);
  expect(shortDay("2030-01-31")).toBe("Thu, 31 Jan");
  expect(videoId("https://www.youtube.com/watch?v=abcdefghijk")).toBe("abcdefghijk");
});
