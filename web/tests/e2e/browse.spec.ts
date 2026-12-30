import { expect, test } from "@playwright/test";
import { looksRight, newEmail, register } from "./helpers";

// These need the sample data from "python -m scripts.seed --demo-accounts".

test("a visitor goes from the home page to a priced show", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Chennai/ }).click();
  const showing = page.locator("section", { has: page.getByRole("heading", { name: "Showing now" }) });
  await expect(showing.getByRole("link", { name: "Monsoon Protocol" })).toBeVisible();
  await expect(showing.getByText("Tickets from ₹").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Best theatres in Chennai" })).toBeVisible();
  await expect(page.getByText(/km from the centre of Chennai, .* tickets from ₹/).first()).toBeVisible();
  await looksRight(page, "home");

  await showing.getByRole("link", { name: "Monsoon Protocol" }).click();
  await expect(page.getByText("Nila Karthik")).toBeVisible();
  await looksRight(page, "movie-page");
  await page.getByRole("link", { name: /See showtimes, from ₹/ }).click();
  await expect(page.locator(".time").first()).toBeVisible();
  await looksRight(page, "movie-shows");
  await page.getByRole("group", { name: "Date" }).getByRole("button").nth(1).click();
  await expect(page).toHaveURL(/on=\d{4}-\d{2}-\d{2}/);
  await page.getByLabel("Sort theatres by").selectOption("price");
  await page.locator(".time").first().click();
  await expect(page.getByRole("heading", { name: "Seats and prices" })).toBeVisible();
  await expect(page.getByText("Recliner")).toBeVisible();
  await expect(page.getByRole("link", { name: "Choose seats" })).toBeVisible();
  await looksRight(page, "show-page");
});

test("search and filters narrow the list and survive a reload", async ({ page }) => {
  await page.goto("/movies?section=all");
  await page.getByLabel("Movie or person").fill("aravind");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.getByText("1 movie", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Neon Chariot" })).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Movie or person")).toHaveValue("aravind");
  await expect(page.getByText("1 movie", { exact: true })).toBeVisible();
  await page.getByLabel("Genre").selectOption("Horror");
  await expect(page.getByRole("heading", { name: "No movies found" })).toBeVisible();
  await page.goto("/movies");
  await looksRight(page, "movie-list");
  await page.getByRole("button", { name: "Coming soon" }).click();
  await expect(page.getByRole("link", { name: "Second Innings Express" })).toBeVisible();
});

test("theatres are ranked from the visitor's own position", async ({ browser }) => {
  const context = await browser.newContext({
    permissions: ["geolocation"],
    geolocation: { latitude: 13.0067, longitude: 80.2574 },
  });
  const page = await context.newPage();
  await page.goto("/");
  await page.getByRole("button", { name: /Chennai/ }).click();
  await page.getByRole("link", { name: "Theatres", exact: true }).click();
  await page.getByRole("button", { name: "Use my location" }).click();
  await expect(page.getByRole("heading", { name: "Best theatres near you" })).toBeVisible();
  await expect(page.locator(".best li").first()).toContainText("Lantern House Cinema");
  await expect(page.locator(".best li").first()).toContainText("0.1 km away");
  await looksRight(page, "theatres");
  await page.locator(".best").getByRole("link", { name: "Lantern House Cinema" }).click();
  await expect(page.getByRole("heading", { name: "Showtimes" })).toBeVisible();
  await expect(page.locator(".time").first()).toBeVisible();
  await looksRight(page, "theatre-page");
  await context.setGeolocation({ latitude: 28.61, longitude: 77.2 });
  await page.reload();
  await page.goto("/theatres");
  await page.getByRole("button", { name: "Use my location" }).click();
  await expect(page.getByText(/You seem to be far from Chennai/)).toBeVisible();
});

test("a refused location still gives distances from the city centre", async ({ page }) => {
  await page.goto("/theatres");
  await page.getByRole("button", { name: /Kochi/ }).click();
  await page.getByRole("button", { name: "Use my location" }).click();
  await expect(page.getByText(/couldn't get your location/)).toBeVisible();
  await expect(page.getByText(/km from the centre of Kochi/).first()).toBeVisible();
  await page.getByLabel("Your city").selectOption({ label: "Pune" });
  await expect(page.getByText("No theatre in Pune has shows on sale this week.")).toBeVisible();
});

test("a customer reviews a movie, changes it and deletes it", async ({ page }) => {
  await page.goto("/movies?section=all&search=lamplighter");
  await page.getByRole("link", { name: "The Last Lamplighter" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "The Last Lamplighter" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Log in" }).last()).toBeVisible();
  const movie = page.url();
  await register(page, "/register", newEmail("reviewer"), "Meera Nair");
  await expect(page).toHaveURL("/");
  await page.goto(movie);
  await page.getByRole("button", { name: "Post review" }).click();
  await expect(page.getByText("Choose a number of stars.")).toBeVisible();
  await page.getByText("4 stars, Very good").click({ force: true });
  const words = `Quiet and lovely ${Date.now()}`;
  await page.getByLabel("Comment (optional)").fill(words);
  await page.getByRole("button", { name: "Post review" }).click();
  const mine = page.locator(".reviews li", { hasText: words });
  await expect(mine).toContainText("Meera");
  await expect(mine).not.toContainText("Nair");
  await page.getByLabel("5 stars, Excellent").focus();
  await page.keyboard.press("ArrowLeft");
  await page.getByRole("button", { name: "Update review" }).click();
  await looksRight(page, "reviews");
  await page.getByRole("button", { name: "Delete my review" }).click();
  await expect(mine).toHaveCount(0);
});
