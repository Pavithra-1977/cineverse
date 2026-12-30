import AxeBuilder from "@axe-core/playwright";
import { type Browser, type Page, expect } from "@playwright/test";

export const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? "";
export const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? "";
export const PASSWORD = "Test-pass-2030";
export const PDF = { name: "licence.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 sample") };

export const newEmail = (kind: string) => `${kind}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;

export async function register(page: Page, path: string, email: string, name: string) {
  await page.goto(path);
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByLabel("Confirm password").fill(PASSWORD);
  await page.locator("main button[type=submit]").click();
}

export async function logIn(page: Page, path: string, email: string, password: string) {
  await page.goto(path);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.locator("main button[type=submit]").click();
}

export async function noAccessibilityProblems(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map((item) => `${item.id}: ${item.nodes[0]?.html}`)).toEqual([]);
}

/** Checks accessibility, and that nothing is wider than a phone. Set E2E_SHOTS to a folder to save pictures. */
export async function looksRight(page: Page, name: string) {
  await noAccessibilityProblems(page);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/${name}.png`, fullPage: true });
  await page.setViewportSize({ width: 360, height: 740 });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, name).toBeLessThanOrEqual(0);
  if (process.env.E2E_SHOTS)
    await page.screenshot({ path: `${process.env.E2E_SHOTS}/${name}-phone.png`, fullPage: true });
  await page.setViewportSize({ width: 1280, height: 800 });
}

/** A new vendor, approved by the administrator, with their dashboard open. */
export async function approvedVendor(browser: Browser, business: string): Promise<Page> {
  const vendor = await (await browser.newContext()).newPage();
  const admin = await (await browser.newContext()).newPage();
  await register(vendor, "/vendor/register", newEmail("vendor"), "Arun Das");
  await vendor.getByLabel("Phone").fill("98765 43210");
  await vendor.getByLabel("Business or theatre name").fill(business);
  await vendor.getByLabel("Business address").fill("9 Lake View Road, Kochi 682001");
  await vendor.getByLabel("Verification documents").setInputFiles(PDF);
  await vendor.getByRole("button", { name: "Send application" }).click();
  await expect(vendor.getByRole("heading", { name: "Verification pending" })).toBeVisible();
  await logIn(admin, "/login", ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(admin).toHaveURL("/admin");
  await admin.goto(`/admin/vendors?search=${encodeURIComponent(business)}`);
  await admin.getByRole("link", { name: business }).click();
  await admin.getByRole("button", { name: "Approve", exact: true }).click();
  await admin.getByRole("dialog").getByRole("button", { name: "Approve" }).click();
  await expect(admin.getByRole("dialog")).toBeHidden();
  await admin.context().close();
  await vendor.goto("/vendor");
  await expect(vendor.getByRole("heading", { name: business })).toBeVisible();
  return vendor;
}

/** Opens the seat map of a sample show, on a day of its own so tests don't share seats. */
export async function openSeats(page: Page, day: number) {
  await page.goto("/movies?section=all&search=monsoon");
  await page.getByRole("link", { name: "Monsoon Protocol" }).click();
  await expect(page).toHaveURL(/\/movies\/[0-9a-f-]+$/);
  await page.goto(`${page.url()}/shows`);
  const dates = page.getByRole("group", { name: "Date" }).getByRole("button");
  const city = page.getByRole("button", { name: /Chennai/ });
  await expect(dates.first().or(city)).toBeVisible();
  if (await city.isVisible()) await city.click();
  await dates.nth(day).click();
  await expect(dates.nth(day)).toHaveAttribute("aria-pressed", "true");
  await page.locator(".time:not(.time--off)").last().click();
  await page.getByRole("link", { name: "Choose seats" }).click();
  await expect(page.getByRole("heading", { name: "Choose your seats" })).toBeVisible();
}

/** A new customer in a browser of their own. */
export async function customer(browser: Browser, name: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await register(page, "/register", newEmail("customer"), name);
  await expect(page).toHaveURL("/");
  return page;
}

/** Finds a seat by its short name, such as B12. */
export const seat = (page: Page, name: string) => {
  const [, row, number] = /^([A-Z]+)(\d+)$/.exec(name)!;
  return page.locator(`.hall--choose button[aria-label^="Row ${row}, seat ${number}, "]`);
};

/** Holds the best seats and opens the payment page. Returns the seat names. */
export async function toCheckout(page: Page, count: string): Promise<string[]> {
  await page.getByLabel("How many seats?").selectOption(count);
  await page.getByRole("button", { name: "Suggest the best seats" }).click();
  await page.getByRole("button", { name: "Hold for 5 minutes" }).click();
  const held = page.getByRole("region", { name: "Your seats" }).locator("strong");
  await expect(held).toContainText("held for you: ");
  const names = (await held.innerText()).split(": ")[1]!.split(", ");
  await page.getByRole("button", { name: "Continue to payment" }).click();
  await expect(page.getByRole("heading", { name: "Check and pay" })).toBeVisible();
  return names;
}
