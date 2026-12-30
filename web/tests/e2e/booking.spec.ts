import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import jsQR from "jsqr";
import { approvedVendor, customer, looksRight, openSeats, seat, toCheckout } from "./helpers";

// These need the sample data from "python -m scripts.seed --demo-accounts".

test("a customer books, fails a payment, pays, downloads the ticket and cancels", async ({ browser }) => {
  const page = await customer(browser, "Asha Rao");
  const other = await customer(browser, "Ben Joseph");
  await openSeats(page, 5);
  const showUrl = page.url();
  const names = await toCheckout(page, "2");
  await other.goto(showUrl);
  await expect(seat(other, names[0]!)).toHaveAttribute("aria-label", /being booked/);

  await expect(page.getByText("This is a simulated payment.")).toBeVisible();
  await expect(page.getByRole("timer")).toHaveText(/^(5:00|4:\d\d)$/);
  await looksRight(page, "checkout");
  await page.getByRole("button", { name: "Try a failed payment" }).click();
  await expect(page.getByText("The simulated payment failed.")).toBeVisible();
  await expect(seat(other, names[0]!)).toHaveAttribute("aria-label", /being booked/);

  await page.getByRole("button", { name: /^Pay ₹/ }).click();
  await expect(page.getByRole("heading", { name: "You're booked" })).toBeVisible();
  await expect(page.getByRole("img", { name: "QR code for the theatre to scan" })).toBeVisible();
  await expect(seat(other, names[0]!)).toHaveAttribute("aria-label", /booked/);
  await expect(seat(other, names[0]!)).not.toHaveAttribute("aria-label", /being booked/);
  await looksRight(page, "ticket");

  const waiting = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download ticket" }).click();
  const file = await waiting;
  expect(file.suggestedFilename()).toMatch(/^cineverse-.+\.png$/);
  const picture = await readFile(await file.path());
  const { pixels, width, height } = await page.evaluate(async (base64) => {
    const bytes = Uint8Array.from(atob(base64), (letter) => letter.charCodeAt(0));
    const image = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
    const pen = new OffscreenCanvas(image.width, image.height).getContext("2d")!;
    pen.drawImage(image, 0, 0);
    const { data } = pen.getImageData(0, 0, image.width, image.height);
    return { pixels: Array.from(data), width: image.width, height: image.height };
  }, picture.toString("base64"));
  expect(jsQR(new Uint8ClampedArray(pixels), width, height)?.data).toMatch(/^CINEVERSE:[\w-]{20,}$/);
  if (process.env.E2E_SHOTS) await file.saveAs(`${process.env.E2E_SHOTS}/downloaded-ticket.png`);

  // Someone else can't open it, even with the address.
  await other.goto(page.url());
  await expect(other.getByRole("alert")).toBeVisible();
  await expect(other.getByText(names.join(", "))).toHaveCount(0);

  await page.getByRole("link", { name: "My bookings", exact: true }).click();
  await expect(page.getByRole("link", { name: "Monsoon Protocol" })).toBeVisible();
  await looksRight(page, "bookings");
  await page.getByRole("link", { name: "Monsoon Protocol" }).click();
  await page.getByRole("button", { name: "Cancel booking" }).click();
  await expect(page.getByRole("dialog")).toContainText("simulated refund");
  await looksRight(page, "cancel-dialog");
  await page.getByRole("dialog").getByRole("button", { name: "Cancel booking" }).click();
  await expect(page.getByRole("heading", { name: "Booking cancelled" })).toBeVisible();
  await expect(page.getByText(/Simulated refund: ₹/)).toBeVisible();
  await expect(page.getByRole("img", { name: /QR code/ })).toHaveCount(0);
  await looksRight(page, "booking-cancelled");
  await page.getByRole("link", { name: "All my bookings" }).click();
  await expect(page.getByText("Nothing booked yet")).toBeVisible();
  await page.getByRole("button", { name: "Past and cancelled" }).click();
  await expect(page.getByText("Cancelled.")).toBeVisible();

  await other.goto(showUrl);
  await expect(seat(other, names[0]!)).toHaveAttribute("aria-label", /available/);
});

test("pressing pay again after a lost reply doesn't pay twice", async ({ browser }) => {
  const page = await customer(browser, "Ravi Menon");
  await openSeats(page, 1);
  await toCheckout(page, "1");
  const keys: string[] = [];
  // The first request reaches the backend, but its answer is lost on the way back.
  await page.route("**/pay", async (route) => {
    keys.push(route.request().postDataJSON().request_key);
    if (keys.length > 1) return route.continue();
    await route.fetch();
    return route.abort();
  });
  await page.getByRole("button", { name: /^Pay ₹/ }).click();
  await expect(page.locator("main [role=alert]")).toBeVisible();
  await page.getByRole("button", { name: /^Pay ₹/ }).click();
  await expect(page.getByRole("heading", { name: "You're booked" })).toBeVisible();
  expect(keys).toHaveLength(2);
  expect(keys[0]).toBe(keys[1]);
  await page.goto("/bookings");
  await expect(page.getByRole("link", { name: "Monsoon Protocol" })).toHaveCount(1);
});

test("giving up the seats ends the unpaid booking", async ({ browser }) => {
  const page = await customer(browser, "Leela Iyer");
  await openSeats(page, 1);
  await toCheckout(page, "1");
  const checkout = page.url();
  await page.getByRole("link", { name: "Back to the seat map" }).click();
  await page.getByRole("button", { name: "Change seats" }).click();
  await expect(page.getByRole("button", { name: "Hold for 5 minutes" })).toBeVisible();
  await page.goto(checkout);
  await expect(page.getByRole("heading", { name: "Your seats were released" })).toBeVisible();
  await looksRight(page, "checkout-released");
});

test("a booking can be made with only the keyboard", async ({ browser }) => {
  const page = await customer(browser, "Nila Varma");
  await openSeats(page, 4);
  /** Presses Tab until the wanted control has the focus, as a keyboard user would. */
  async function tabTo(name: RegExp) {
    for (let press = 0; press < 80; press++) {
      const label = await page.evaluate(() => {
        const at = document.activeElement as HTMLElement | null;
        return at?.getAttribute("aria-label") ?? at?.textContent?.trim() ?? "";
      });
      if (name.test(label)) return;
      await page.keyboard.press("Tab");
    }
    throw new Error(`Tab never reached ${name}`);
  }
  await tabTo(/^Row [A-Z]+, seat \d+, /);
  for (let row = 0; row < 3; row++) await page.keyboard.press("ArrowDown");
  while (!(await page.locator(":focus").getAttribute("aria-label"))?.includes("available"))
    await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("region", { name: "Your seats" }).getByText("1 seat: ")).toBeVisible();
  await tabTo(/^Hold for 5 minutes$/);
  await page.keyboard.press("Enter");
  await expect(page.getByText("1 seat held for you")).toBeVisible();
  await tabTo(/^Continue to payment$/);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Check and pay" })).toBeVisible();
  await tabTo(/^Pay ₹/);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "You're booked" })).toBeVisible();
});

test("vendors have no customer booking pages", async ({ browser }) => {
  const vendor = await approvedVendor(browser, `Booking Check ${Date.now()}`);
  await expect(vendor.getByRole("link", { name: "My bookings" })).toHaveCount(0);
  await vendor.goto("/bookings");
  await expect(vendor.getByRole("heading", { name: "My bookings" })).toHaveCount(0);
});
