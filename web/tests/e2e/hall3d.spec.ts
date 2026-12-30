import { type Page, expect, test } from "@playwright/test";
import { customer, looksRight, openSeats, seat } from "./helpers";

// These need the sample data from "python -m scripts.seed --demo-accounts".

const about = (page: Page) => page.locator(".hall3d__about");
const view = (page: Page) => page.getByRole("img", { name: /hall in 3D|as seen from seat/ });
const bar = (page: Page) => page.getByRole("region", { name: "Your seats" });

async function open3d(page: Page) {
  await page.getByRole("button", { name: "3D view" }).click();
  await expect(view(page).locator("canvas")).toBeVisible();
  await view(page).scrollIntoViewIfNeeded();
}

/** Moves the mouse over the hall, as a person would, until it is on a seat like the one wanted. */
async function pointAt(page: Page, wanted: RegExp) {
  const box = (await view(page).boundingBox())!;
  for (let y = 0.75; y > 0.3; y -= 0.05)
    for (let x = 0.3; x < 0.7; x += 0.03) {
      await page.mouse.move(box.x + box.width * x, box.y + box.height * y);
      const text = await about(page).innerText();
      if (wanted.test(text)) return text.split(" ")[0]!;
    }
  throw new Error(`No seat like ${wanted} was found`);
}

test("a seat can be chosen in 3D, held, and seen by others", async ({ browser }) => {
  const asha = await customer(browser, "Asha Rao");
  const ben = await customer(browser, "Ben Joseph");
  await openSeats(asha, 1);
  await expect(asha.getByRole("button", { name: "2D map" })).toHaveAttribute("aria-pressed", "true");
  await ben.goto(asha.url());
  await open3d(asha);
  await looksRight(asha, "hall-3d");
  await view(asha).scrollIntoViewIfNeeded();

  // Dragging turns the hall and chooses nothing.
  const box = (await view(asha).boundingBox())!;
  await asha.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await asha.mouse.down();
  await asha.mouse.move(box.x + box.width / 2 + 60, box.y + box.height / 2, { steps: 5 });
  await asha.mouse.up();
  await expect(bar(asha).getByText("Select seats on the map")).toBeVisible();

  const name = await pointAt(asha, /available$/);
  await asha.mouse.down();
  await asha.mouse.up();
  await expect(bar(asha).getByText(`1 seat: ${name}`)).toBeVisible();
  await expect(about(asha)).toContainText("selected");

  // Both maps share one choice.
  await asha.getByRole("button", { name: "2D map" }).click();
  await expect(seat(asha, name)).toHaveAttribute("aria-pressed", "true");
  await open3d(asha);
  await asha.getByRole("button", { name: "Hold for 5 minutes" }).click();
  await expect(bar(asha).getByText("1 seat held for you")).toBeVisible();
  await expect(seat(ben, name)).toHaveAttribute("aria-label", /being booked/);

  // Ben's 3D view counts the seat as taken, and changes when it is released.
  await open3d(ben);
  const free = async () => Number(/(\d+) of/.exec((await view(ben).getAttribute("aria-label"))!)![1]);
  const before = await free();
  await asha.getByRole("button", { name: "Change seats" }).click();
  await expect.poll(free).toBe(before + 1);
});

test("the camera works with the keyboard, and shows the view from a seat", async ({ page }) => {
  await openSeats(page, 6);
  await page.getByLabel("How many seats?").selectOption("2");
  await page.getByRole("button", { name: "Suggest the best seats" }).click();
  await expect(bar(page).getByText("2 seats: ")).toBeVisible();
  await open3d(page);
  const picture = () => view(page).screenshot();
  const first = await picture();
  for (const name of ["Turn left", "Move closer"]) {
    const old = await picture();
    await page.getByRole("button", { name }).focus();
    await page.keyboard.press("Enter");
    await expect.poll(async () => (await picture()).equals(old)).toBe(false);
  }
  await page.getByRole("button", { name: /^See the screen from [A-Z]+\d+$/ }).focus();
  await page.keyboard.press("Enter");
  await expect(view(page)).toHaveAttribute("aria-label", /The screen as seen from seat/);
  await page.waitForTimeout(1500);
  await looksRight(page, "hall-3d-seat");
  await page.getByRole("button", { name: "Back to the whole hall" }).click();
  await expect(view(page)).toHaveAttribute("aria-label", /The hall in 3D/);
  expect((await picture()).equals(first)).toBe(false);
});

test("a device without 3D is sent back to the 2D map", async ({ page }) => {
  await page.addInitScript(() => {
    const real = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, ...rest: unknown[]) {
      return /webgl/.test(kind) ? null : (real as (...args: unknown[]) => unknown).call(this, kind, ...rest);
    } as typeof real;
  });
  await openSeats(page, 6);
  await page.getByRole("button", { name: "3D view" }).click();
  await expect(page.getByText("The 3D view couldn't start on this device.")).toBeVisible();
  await page.getByRole("button", { name: "2D map" }).click();
  await expect(seat(page, "A1")).toBeVisible();
});

test("on a phone, a tap chooses a seat and the page can still be scrolled", async ({ browser }) => {
  const phone = await browser.newContext({ hasTouch: true, isMobile: true, viewport: { width: 360, height: 740 } });
  const page = await phone.newPage();
  await openSeats(page, 6);
  await open3d(page);
  await expect(view(page).locator("canvas")).toHaveCSS("touch-action", "pan-y");
  const chosen = bar(page).getByText(/^1 seat: /);
  const box = (await view(page).boundingBox())!;
  for (let y = 0.8; y > 0.4 && !(await chosen.isVisible()); y -= 0.05)
    await page.touchscreen.tap(box.x + box.width * 0.4, box.y + box.height * y);
  await expect(chosen).toBeVisible();
});
