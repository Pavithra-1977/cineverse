import { type Page, expect, test } from "@playwright/test";
import { customer, logIn, looksRight } from "./helpers";

const CHAT = /\/api\/v1\/chat$/;

/** A new customer with a city chosen. */
async function inChennai(page: Page) {
  await page.getByLabel("Your city").selectOption({ label: "Chennai" });
  await expect(page.getByRole("heading", { name: "Showing now" })).toBeVisible();
}

const openChat = async (page: Page) => {
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  return page.getByRole("dialog", { name: "Ask CineVerse" });
};

test("suggestions follow what a customer likes and say why", async ({ browser }) => {
  const page = await customer(browser, "Nila Raman");
  await inChennai(page);
  const top = page.getByRole("region", { name: /^(New|Top rated) in Chennai$/ });
  await expect(top.getByRole("listitem").first()).toBeVisible();
  await looksRight(page, "home-new-customer");

  await top.getByRole("link", { name: "Choose what you like" }).click();
  await page.getByRole("checkbox", { name: "Thriller" }).check();
  await page.getByRole("checkbox", { name: "Tamil" }).check();
  await page.getByRole("button", { name: "Save what I like" }).click();
  await expect(page.getByText("Saved. Your suggestions are updated.")).toBeVisible();
  await looksRight(page, "preferences");

  await page.getByRole("link", { name: "CineVerse", exact: true }).click();
  const mine = page.getByRole("region", { name: "Suggested for you" });
  await expect(mine.getByRole("listitem").first()).toContainText("Because you like Thriller");
  await expect(mine.getByRole("link", { name: "Change what you like" })).toBeVisible();
  await looksRight(page, "home-suggestions");

  await page.goto("/profile");
  await expect(page.getByRole("checkbox", { name: "Thriller" })).toBeChecked();
});

test("the assistant asks visitors to log in and is hidden from vendors", async ({ page }) => {
  await page.goto("/");
  const chat = await openChat(page);
  await expect(chat.getByRole("link", { name: "Log in to ask" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(chat).toBeHidden();
  await expect(page.getByRole("button", { name: "Ask", exact: true })).toBeFocused();

  test.skip(!process.env.E2E_DEMO_PASSWORD, "Needs the demo vendor");
  await logIn(page, "/login", "vendor@demo.example", process.env.E2E_DEMO_PASSWORD!);
  await expect(page).toHaveURL("/vendor");
  await page.goto("/movies");
  await expect(page.getByRole("link", { name: "Vendor area" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Ask", exact: true })).toBeHidden();
});

test("without a key the assistant says so", async ({ browser }) => {
  const page = await customer(browser, "Ravi Menon");
  // Answered here, so this test also passes on a computer that has a key.
  await page.route(CHAT, (route) => route.fulfill({ json: { available: false } }));
  const chat = await openChat(page);
  await expect(chat.getByText("The assistant isn't switched on yet.")).toBeVisible();
  await looksRight(page, "chat-off");
  await chat.getByRole("link", { name: "Search movies" }).click();
  await expect(page).toHaveURL("/movies");
  await expect(chat).toBeHidden();
});

test("chat panel with prepared answers", async ({ browser }) => {
  const page = await customer(browser, "Meera Pillai");
  await inChennai(page);
  const sent: { question: string; conversation_id?: string }[] = [];
  const show = {
    kind: "show",
    id: "11111111-1111-4111-8111-111111111111",
    movie_title: "Monsoon Protocol",
    theatre_name: "Coral Marina",
    address: "27 Beach Road",
    starts_at: "2030-01-31T13:00:00Z",
    language: "Tamil",
    format: "2D",
    from_paise: 18000,
    available: 42,
    categories: [],
  };
  const seats = { ...show, categories: [{ category: "GOLD", price_paise: 24000, available: 1 }] };
  await page.route(CHAT, async (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: { available: true } });
    sent.push(route.request().postDataJSON());
    if (sent.length === 2) {
      const error = { code: "CHAT_BUSY", message: "The assistant is busy. Please try again in a minute." };
      return route.fulfill({ status: 503, json: { error } });
    }
    await new Promise((done) => setTimeout(done, 300));
    const first = sent.length === 1;
    const text = first ? "Monsoon Protocol is on at 6:30 PM." : "One Gold seat is free.";
    return route.fulfill({ json: { conversation_id: "chat-1", text, cards: [first ? show : seats] } });
  });

  const chat = await openChat(page);
  await expect(chat.getByText("free seats in Chennai.")).toBeVisible();
  await looksRight(page, "chat-start");
  await chat.getByRole("button", { name: "What's showing today?" }).click();
  await expect(chat.getByText("Looking it up…")).toBeVisible();
  await expect(chat.getByText("Monsoon Protocol is on at 6:30 PM.")).toBeVisible();
  await expect(chat.getByText("From ₹180, 42 seats left")).toBeVisible();
  await expect(chat.getByRole("link", { name: /Monsoon Protocol, 31 Jan 2030, 6:30/ })).toBeVisible();

  // A failed question goes back in the box, ready to send again.
  const box = chat.getByLabel("Your question");
  await box.fill("Any Gold seats?");
  await box.press("Enter");
  await expect(chat.getByRole("alert")).toContainText("The assistant is busy.");
  await expect(box).toHaveValue("Any Gold seats?");
  await box.press("Enter");
  await expect(chat.getByText("Gold ₹240, 1 seat free")).toBeVisible();
  expect(sent[2]).toMatchObject({ question: "Any Gold seats?", conversation_id: "chat-1" });
  expect(sent[0]).toHaveProperty("city_id");
  await looksRight(page, "chat");

  // The chat is still there after opening a card and coming back.
  await chat.getByRole("link", { name: /Monsoon Protocol/ }).first().click();
  await expect(page).toHaveURL(`/shows/${show.id}`);
  await expect(chat).toBeHidden();
  await expect((await openChat(page)).getByText("One Gold seat is free.")).toBeVisible();
});
