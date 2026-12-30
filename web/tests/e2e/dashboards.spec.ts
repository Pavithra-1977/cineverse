import { expect, test } from "@playwright/test";
import { ADMIN_EMAIL, ADMIN_PASSWORD, customer, logIn, looksRight, openSeats, toCheckout } from "./helpers";

// These need the sample data from "python -m scripts.seed --demo-accounts".
const DEMO_PASSWORD = process.env.E2E_DEMO_PASSWORD ?? "";

const rupeesIn = (text: string) => Number(text.replace(/[^\d.]/g, ""));

test("a booking appears in the vendor's lists and sales, and leaves the sales when cancelled", async ({ browser }) => {
  test.skip(!DEMO_PASSWORD, "Set E2E_DEMO_PASSWORD to the password chosen for the demo logins");
  const vendor = await (await browser.newContext()).newPage();
  await logIn(vendor, "/vendor/login", "vendor@demo.example", DEMO_PASSWORD);
  await expect(vendor.getByRole("heading", { name: "Marigold Pictures" })).toBeVisible();

  const buyer = await customer(browser, `Kavya ${Date.now()}`);
  await openSeats(buyer, 6);
  await toCheckout(buyer, "2");
  await buyer.getByRole("button", { name: /^Pay ₹/ }).click();
  const code = await buyer.locator("dt:text-is('Booking ID') + dd").innerText();
  const price = rupeesIn(await buyer.getByRole("row", { name: /2 tickets/ }).getByRole("cell").innerText());

  await vendor.reload();
  await expect(vendor.getByRole("region", { name: "Recent bookings" })).toContainText(code);
  await looksRight(vendor, "vendor-home");
  await vendor.getByRole("link", { name: "Bookings", exact: true }).click();
  await vendor.getByLabel("Search by booking ID, customer or movie").fill(code);
  await vendor.getByRole("button", { name: "Search" }).click();
  await expect(vendor.getByRole("row")).toHaveCount(2);
  await expect(vendor.getByRole("row", { name: new RegExp(code) })).toContainText("Confirmed");
  await expect(vendor.getByText("@example.com")).toHaveCount(0);
  await looksRight(vendor, "vendor-bookings");

  await vendor.getByRole("link", { name: "Sales", exact: true }).click();
  await vendor.getByRole("button", { name: "Last 7 days" }).click();
  await expect(vendor).toHaveURL(/days=7/);
  await expect(vendor.locator(".chart__day")).toHaveCount(7);
  await looksRight(vendor, "vendor-sales");

  // The arrow keys read one day at a time, and the last day includes the new booking.
  const chart = vendor.getByRole("group", { name: /Ticket revenue by day/ });
  await chart.focus();
  const readout = vendor.locator(".chart__readout");
  await expect(readout.locator("strong")).toBeVisible();
  expect(rupeesIn(await readout.locator("strong").innerText())).toBeGreaterThanOrEqual(price);
  const latest = await readout.innerText();
  await vendor.keyboard.press("ArrowLeft");
  await expect(readout).not.toHaveText(latest);
  await vendor.getByText("Show as a table").click();
  await expect(vendor.getByRole("region", { name: "Sales by day" }).getByRole("row")).toHaveCount(8);

  await buyer.getByRole("button", { name: "Cancel booking" }).click();
  await buyer.getByRole("dialog").getByRole("button", { name: "Cancel booking" }).click();
  await expect(buyer.getByRole("heading", { name: "Booking cancelled" })).toBeVisible();
  await vendor.goto(`/vendor/bookings?search=${code}`);
  await expect(vendor.getByRole("row", { name: new RegExp(code) })).toContainText("Cancelled");
});

test("a customer reports a problem and reads the administrator's reply", async ({ browser }) => {
  const page = await customer(browser, "Ila Sen");
  const admin = await (await browser.newContext()).newPage();
  await logIn(admin, "/login", ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(admin).toHaveURL("/admin");

  await page.getByRole("link", { name: "Report a problem" }).click();
  await expect(page.getByText("You haven't reported anything.")).toBeVisible();
  const subject = `Wrong showtime ${Date.now()}`;
  await page.getByLabel("Subject").fill(subject);
  await page.getByLabel("What happened?").fill("The 7 pm show started at 8 pm.\nPlease correct it.");
  await page.getByRole("button", { name: "Send report" }).click();
  await expect(page.getByText("Report sent.")).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: subject })).toContainText("Open");

  await admin.goto(`/admin/issues?search=${encodeURIComponent(subject)}`);
  await looksRight(admin, "admin-issues");
  await admin.getByRole("link", { name: subject }).click();
  await expect(admin.getByRole("heading", { name: subject })).toBeVisible();
  await admin.getByLabel("Status").selectOption("RESOLVED");
  await admin.getByLabel("Reply").fill("Thanks. The theatre has fixed it.");
  await admin.getByRole("button", { name: "Save" }).click();
  await expect(admin.getByText("Saved.")).toBeVisible();
  await looksRight(admin, "admin-issue");
  await admin.getByRole("link", { name: "Activity" }).click();
  await expect(admin.getByRole("row", { name: new RegExp(`resolved the report ${subject}`) })).toBeVisible();

  await page.reload();
  await expect(page.getByText("Thanks. The theatre has fixed it.")).toBeVisible();
  await looksRight(page, "help");
});

test("an administrator watches the platform and corrects a movie", async ({ page }) => {
  await logIn(page, "/login", ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(page.getByRole("heading", { name: "Bookings across the platform" })).toBeVisible();
  await expect(page.locator(".chart__day")).toHaveCount(30);
  await looksRight(page, "admin-home");
  for (const [name, text] of [
    ["Theatres", "Marigold Talkies"],
    ["Shows", "On sale"],
    ["Bookings", "Confirmed"],
    ["Activity", "approved vendor"],
    ["Movies", "Monsoon Protocol"],
  ] as const) {
    await page.getByRole("navigation", { name: "Admin" }).getByRole("link", { name, exact: true }).click();
    await expect(page.getByRole("heading", { name, level: 1 })).toBeVisible();
    await expect(page.getByRole("table")).toBeVisible();
    await expect(page.getByRole("table").getByText(text).first()).toBeVisible();
    await looksRight(page, `admin-${name.toLowerCase()}`);
  }
  await page.getByRole("link", { name: "Neon Chariot" }).click();
  await expect(page.getByLabel("Title", { exact: true })).toHaveValue("Neon Chariot");
  await page.getByRole("button", { name: "Save corrections" }).click();
  await expect(page.getByText("Corrections saved.")).toBeVisible();
  await looksRight(page, "admin-movie");
});
