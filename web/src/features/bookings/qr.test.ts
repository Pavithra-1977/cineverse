import jsQR from "jsqr";
import { expect, test } from "vitest";
import { qrPath } from "./qr";
import { wrapWords } from "./ticketImage";

test("a scanner reads back exactly what went into the QR code", () => {
  const text = "CINEVERSE:Zk3-x_9QvT0aLm2RrB7uYhW4sNcE8dJfK1gPpOoIiUu";
  const { size, path } = qrPath(text);
  const scale = 4;
  const side = size * scale;
  const pixels = new Uint8ClampedArray(side * side * 4).fill(255);
  for (const [, x, y] of path.matchAll(/M(\d+) (\d+)/g))
    for (let dy = 0; dy < scale; dy++)
      for (let dx = 0; dx < scale; dx++) {
        const at = ((Number(y) * scale + dy) * side + Number(x) * scale + dx) * 4;
        pixels.fill(0, at, at + 3);
      }
  expect(jsQR(pixels, side, side)?.data).toBe(text);
});

test("long titles wrap onto more lines", () => {
  const measure = (text: string) => text.length;
  expect(wrapWords("The Last Lamplighter of Kochi", 12, measure)).toEqual(["The Last", "Lamplighter", "of Kochi"]);
  expect(wrapWords("Short", 12, measure)).toEqual(["Short"]);
});
