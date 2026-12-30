import { expect, test } from "@playwright/test";
import { ADMIN_EMAIL, approvedVendor, looksRight } from "./helpers";

const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);
const soon = (days: number) =>
  new Date(Date.now() + days * 86_400_000).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });

test("a vendor sets up a theatre and publishes a priced show, which another vendor can't open", async ({ browser }) => {
  test.skip(!ADMIN_EMAIL, "Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD");
  test.setTimeout(120_000);
  const stamp = Date.now();
  const page = await approvedVendor(browser, `Lotus Talkies ${stamp}`);

  await page.getByRole("link", { name: "Add a theatre" }).click();
  await page.getByLabel("Theatre name").fill("Lotus Lakeside");
  await page.getByLabel("City").selectOption({ label: "Kochi" });
  await page.getByLabel("Address").fill("9 Lake View Road, Kochi 682001");
  await page.getByLabel("Latitude").fill("76.2673");
  await page.getByLabel("Longitude").fill("9.9312");
  await page.getByText("Wheelchair access").click();
  await looksRight(page, "theatre-form");
  await page.getByRole("button", { name: "Add theatre" }).click();
  await expect(page.getByText(/km from Kochi/)).toBeVisible();
  await page.getByLabel("Latitude").fill("9.9312");
  await page.getByLabel("Longitude").fill("76.2673");
  await page.getByRole("button", { name: "Add theatre" }).click();
  await expect(page.getByRole("heading", { name: "Lotus Lakeside" })).toBeVisible();
  const theatreUrl = page.url();

  await page.getByLabel("New screen name").fill("Screen 1");
  await page.getByRole("button", { name: "Add screen" }).click();
  await page.getByRole("link", { name: "Arrange seats for Screen 1" }).click();
  await page.getByLabel("Rows").fill("5");
  await page.getByLabel("Seats across").fill("9");
  await page.getByRole("button", { name: "Create seats" }).click();
  await expect(page.getByText("40 seats in total")).toBeVisible();
  await page.getByRole("button", { name: "Row A, seat 1", exact: true }).click();
  await expect(page.getByText("39 seats in total")).toBeVisible();
  await page.getByRole("button", { name: "Row A, column 1, gap" }).press("ArrowDown");
  await expect(page.getByRole("button", { name: "Row B, seat 1", exact: true })).toBeFocused();
  await page.getByRole("link", { name: "Movies" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
  await looksRight(page, "layout");
  await page.getByRole("button", { name: "Save seats" }).click();
  await expect(page.getByText("Seats saved.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("39 seats in total")).toBeVisible();
  const layoutUrl = page.url();

  const title = `Paper Lanterns ${stamp}`;
  await page.getByRole("link", { name: "Movies" }).click();
  await page.getByRole("link", { name: "Add movie" }).click();
  await page.getByLabel("Title", { exact: true }).fill(title);
  await page.getByLabel("Description").fill("Two sisters reopen their family's lantern shop.");
  await page.getByLabel("Running time in minutes").fill("105");
  await page.getByLabel("Release date").fill("2026-01-01");
  await page.getByLabel("Age rating").selectOption("U");
  await page.getByRole("button", { name: "Add movie" }).click();
  await expect(page.getByText("Choose at least one.").first()).toBeVisible();
  await page.getByText("Drama", { exact: true }).click();
  await page.getByText("Malayalam", { exact: true }).click();
  await page.getByText("2D", { exact: true }).click();
  await page.getByRole("button", { name: "Add a person" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Mira Sen");
  await page.getByLabel("Plays").fill("Leela");
  await page.getByRole("button", { name: "Add movie" }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await page.getByLabel("Upload poster").setInputFiles({ name: "p.png", mimeType: "image/png", buffer: PNG });
  const image = page.waitForResponse((reply) => reply.url().includes("/object/public/posters/"));
  await page.getByRole("button", { name: "Upload", exact: true }).click();
  expect((await image).status()).toBe(200);
  await expect(page.getByText("Poster saved.")).toBeVisible();
  await looksRight(page, "movie");
  const movieUrl = page.url();

  await page.goto("/vendor/movies");
  await expect(page.getByText("Neon Chariot").first()).toBeVisible();
  await looksRight(page, "movies");

  await page.goto(theatreUrl);
  await page.getByLabel("Find a movie to add").fill(title);
  await page.getByRole("button", { name: "Search" }).click();
  await page.getByRole("button", { name: `Add ${title}` }).click();
  await expect(page.getByRole("button", { name: `Remove ${title}` })).toBeVisible();
  await looksRight(page, "theatre");

  const fillShow = async (time: string) => {
    await page.goto(theatreUrl);
    await page.getByRole("link", { name: "Schedule a show" }).click();
    await page.getByLabel("Date").fill(soon(3));
    await page.getByLabel("Start time").fill(time);
    await page.getByLabel("Silver price").fill("120");
    await page.getByLabel("Gold price").fill("180.50");
    await page.getByLabel("Recliner price").fill("380");
  };
  await fillShow("18:30");
  await expect(page.getByText("The screen is free again at 8:30 pm")).toBeVisible();
  await looksRight(page, "show-form");
  await page.getByRole("button", { name: "Publish show" }).click();
  await expect(page.getByText("On sale")).toBeVisible();
  await expect(page.getByLabel("Gold price")).toHaveValue("180.5");
  await expect(page.getByLabel("Start time")).toHaveValue("18:30");
  const showUrl = page.url();
  await looksRight(page, "show");

  await fillShow("19:00");
  await page.getByRole("button", { name: "Publish show" }).click();
  await expect(page.getByText(/This overlaps Paper Lanterns/)).toBeVisible();

  const rival = await approvedVendor(browser, `Rival Screens ${stamp}`);
  for (const url of [theatreUrl, layoutUrl, showUrl]) {
    await rival.goto(url);
    await expect(rival.getByText(/not found\./)).toBeVisible();
  }
  await rival.goto(movieUrl);
  await expect(rival.getByText("Only whoever added it can change these details.")).toBeVisible();
  await expect(rival.getByRole("button", { name: "Save movie" })).toHaveCount(0);

  await page.goto(showUrl);
  await page.getByLabel("Silver price").fill("99");
  await page.getByRole("button", { name: "Save prices" }).click();
  await expect(page.getByText("Prices saved.")).toBeVisible();
  await page.getByRole("button", { name: "Close sales" }).click();
  await expect(page.getByText("Sales closed")).toBeVisible();
  await page.goto("/vendor/shows");
  await expect(page.getByRole("link", { name: title })).toBeVisible();
  await looksRight(page, "shows");
  await page.getByRole("link", { name: title }).click();
  await page.getByRole("button", { name: "Cancel show" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Cancel the show" }).click();
  await expect(page.getByText("Cancelled")).toBeVisible();
  await expect(page.getByRole("button", { name: "Save prices" })).toHaveCount(0);
});
