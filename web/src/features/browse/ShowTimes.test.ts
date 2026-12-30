import { expect, test } from "vitest";
import { seatsLeft } from "./ShowTimes";

test("each show says how easy it is to get a seat", () => {
  const show = { open: true, seats: 100, available: 60 };
  expect(seatsLeft(show)).toBe("60 seats");
  expect(seatsLeft({ ...show, available: 12 })).toBe("Only 12 left");
  expect(seatsLeft({ ...show, available: 0 })).toBe("Sold out");
  expect(seatsLeft({ ...show, open: false })).toBe("Sales closed");
});
