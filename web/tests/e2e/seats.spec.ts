import { expect, test } from "@playwright/test";
import { ADMIN_EMAIL, ADMIN_PASSWORD, customer, logIn, looksRight, newEmail, openSeats, register, seat } from "./helpers";

// These need the sample data from "python -m scripts.seed --demo-accounts".

test("two customers see each other's holds as they happen", async ({ browser }) => {
  const asha = await customer(browser, "Asha Rao");
  const ben = await customer(browser, "Ben Joseph");
  await openSeats(asha, 2);
  await ben.goto(asha.url());
  await expect(ben.getByRole("heading", { name: "Choose your seats" })).toBeVisible();

  await asha.getByLabel("How many seats?").selectOption("3");
  await asha.getByLabel("Seat type").selectOption("GOLD");
  await asha.getByRole("button", { name: "Suggest the best seats" }).click();
  await expect(asha.getByText(/The best 3 seats together: row/)).toBeVisible();
  const bar = asha.getByRole("region", { name: "Your seats" });
  const text = await bar.locator("strong").innerText();
  const [first, second, third] = text.replace("3 seats: ", "").split(", ") as [string, string, string];
  await looksRight(asha, "seats-chosen");

  // Ben has chosen one of the same seats, but hasn't held it.
  await seat(ben, second).click();
  await expect(seat(ben, second)).toHaveAttribute("aria-pressed", "true");

  await asha.getByRole("button", { name: "Hold for 5 minutes" }).click();
  await expect(bar.getByText("3 seats held for you")).toBeVisible();
  await expect(bar.getByRole("timer")).toHaveText(/^(5:00|4:5\d)$/);
  await expect(ben.getByText(`${second} was just taken by someone else.`)).toBeVisible();
  for (const name of [first, second, third]) await expect(seat(ben, name)).toHaveAttribute("aria-label", /being booked/);
  await looksRight(asha, "seats-held");
  await looksRight(ben, "seats-processing");

  // Reloading keeps the hold and the time already used.
  await asha.reload();
  await expect(bar.getByText("3 seats held for you")).toBeVisible();
  await expect(bar.getByRole("timer")).toHaveText(/^4:/);

  await bar.getByRole("button", { name: "Change seats" }).click();
  await expect(bar.getByText(`3 seats: `)).toBeVisible();
  await expect(seat(ben, first)).toHaveAttribute("aria-label", /available/);
  await seat(asha, first).click();
  await expect(bar.getByText("2 seats: ")).toBeVisible();
  await expect(asha.getByText(/just taken/)).toHaveCount(0);
});

test("a visitor's choice survives logging in", async ({ page, browser }) => {
  const email = newEmail("seats");
  const setup = await (await browser.newContext()).newPage();
  await register(setup, "/register", email, "Meera Nair");
  await expect(setup).toHaveURL("/");

  await openSeats(page, 3);
  await page.getByLabel("How many seats?").selectOption("1");
  await page.getByRole("button", { name: "Suggest the best seats" }).click();
  const chosen = page.getByRole("region", { name: "Your seats" }).locator("strong");
  await expect(chosen).toContainText("1 seat: ");
  const words = await chosen.innerText();
  await page.getByRole("button", { name: "Log in to hold these seats" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("Test-pass-2030");
  await page.locator("main button[type=submit]").click();
  await expect(chosen).toHaveText(words);
  await page.getByRole("button", { name: "Hold for 5 minutes" }).click();
  await expect(page.getByText("1 seat held for you")).toBeVisible();
  await page.getByRole("button", { name: "Change seats" }).click();
  await expect(page.getByRole("button", { name: "Hold for 5 minutes" })).toBeVisible();
});

test("seats can be chosen with the keyboard, up to ten", async ({ page }) => {
  await openSeats(page, 4);
  await page.getByLabel("How many seats?").selectOption("10");
  await page.getByRole("button", { name: "Suggest the best seats" }).click();
  const bar = page.getByRole("region", { name: "Your seats" });
  await expect(bar.getByText("10 seats: ")).toBeVisible();
  await seat(page, "A1").focus();
  await page.keyboard.press("Enter");
  await expect(bar.getByText("You can choose up to 10 seats.")).toBeVisible();
  await page.keyboard.press("ArrowRight");
  await expect(seat(page, "A2")).toBeFocused();
  await page.keyboard.press("ArrowDown");
  await expect(seat(page, "B2")).toBeFocused();
});

test("administrators can look at the map but not choose", async ({ page }) => {
  await logIn(page, "/login", ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(page).toHaveURL("/admin");
  await openSeats(page, 5);
  await expect(page.getByText("Only customer accounts can book seats.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Suggest the best seats" })).toHaveCount(0);
});
