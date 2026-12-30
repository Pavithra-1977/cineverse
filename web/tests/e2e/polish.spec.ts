import { expect, test } from "@playwright/test";
import { customer, noAccessibilityProblems, openSeats } from "./helpers";

// The last test needs the sample data from "python -m scripts.seed --demo-accounts".

test("changing page updates the title and moves the keyboard to the new page", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("CineVerse, movie tickets");
  await page.getByRole("link", { name: "Theatres", exact: true }).click();
  await expect(page).toHaveTitle("Theatres · CineVerse");
  await expect(page.locator("main")).toBeFocused();
  await expect(page.locator("[data-page-name]")).toHaveText("Page: Theatres");
  await page.goBack();
  await expect(page).toHaveTitle("CineVerse, movie tickets");
  await page.goto("/movies?section=all&search=monsoon");
  await page.getByRole("link", { name: "Monsoon Protocol" }).click();
  await expect(page).toHaveTitle("Monsoon Protocol · CineVerse");
});

test("a slow backend is explained", async ({ page }) => {
  let answer = () => {};
  const waiting = new Promise<void>((done) => {
    answer = done;
  });
  await page.route("**/api/v1/cities", async (route) => {
    await waiting;
    await route.continue();
  });
  await page.goto("/");
  const notice = page.getByText("The server may be waking up");
  await expect(notice).toBeVisible({ timeout: 8_000 });
  await noAccessibilityProblems(page);
  answer();
  await expect(notice).toBeHidden();
  await expect(page.getByRole("button", { name: /Kochi/ })).toBeVisible();
});

test("someone with a saved city isn't asked for it again while their profile loads", async ({ browser }) => {
  const page = await customer(browser, "Tara Bose");
  const saved = page.waitForResponse((reply) => reply.url().endsWith("/me") && reply.request().method() === "PATCH");
  await page.getByRole("button", { name: /Kochi/ }).click();
  await saved;
  // As on another device: logged in, but this browser doesn't know the city.
  await page.evaluate(() => localStorage.removeItem("cineverse-city"));
  await page.route("**/api/v1/me", async (route) => {
    await new Promise((done) => setTimeout(done, 1000));
    await route.continue();
  });
  await page.goto("/theatres");
  const chooser = page.getByRole("heading", { name: "Choose your city" });
  const known = page.getByRole("heading", { name: "All theatres in Kochi" });
  await expect(chooser.or(known)).toBeVisible();
  await expect(known).toBeVisible({ timeout: 1 });
});

test("a page whose code can't be downloaded offers a reload", async ({ page }) => {
  await page.goto("/");
  await page.route(/HelpPage|LoginPage/, (route) => route.abort());
  await page.getByRole("link", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "This page stopped working" })).toBeVisible();
  await page.unroute(/HelpPage|LoginPage/);
  await page.getByRole("button", { name: "Reload" }).click();
  await expect(page.getByRole("heading", { name: "Log in" })).toBeVisible();
});

test("the browser's safety rules don't block any part of the site", async ({ browser }) => {
  const page = await customer(browser, "Isha Nair");
  const blocked: string[] = [];
  page.on("console", (line) => {
    if (/content security policy|permissions policy/i.test(line.text())) blocked.push(line.text());
  });
  await openSeats(page, 6);
  await page.getByRole("link", { name: "Monsoon Protocol" }).first().click();
  await expect(page.getByRole("img", { name: "Monsoon Protocol poster" })).toBeVisible();
  const loaded = await page
    .getByRole("img", { name: "Monsoon Protocol poster" })
    .evaluate((image: HTMLImageElement) => image.decode().then(() => image.naturalWidth > 0));
  expect(loaded).toBe(true);
  const shape = await page.getByRole("img", { name: "Monsoon Protocol poster" }).boundingBox();
  expect(shape!.width / shape!.height).toBeCloseTo(2 / 3, 1);
  for (const path of ["/theatres", "/profile", "/bookings", "/help"]) {
    await page.goto(path);
    await expect(page.locator("main h1")).toBeVisible();
  }
  expect(blocked).toEqual([]);
});
