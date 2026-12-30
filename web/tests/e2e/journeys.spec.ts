import { expect, test } from "@playwright/test";
import { ADMIN_EMAIL, ADMIN_PASSWORD, PDF, logIn, newEmail, noAccessibilityProblems, register } from "./helpers";

test("a customer signs up, saves a city and profile, and logs out", async ({ page }) => {
  await register(page, "/register", newEmail("customer"), "Meera Nair");
  await expect(page).toHaveURL("/");
  await page.getByRole("button", { name: /Kochi/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Kochi");
  await page.getByRole("link", { name: "Profile" }).click();
  await page.getByLabel("Phone").fill("12");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Enter a phone number with 10 to 15 digits")).toBeVisible();
  await page.getByLabel("Phone").fill("98765 43210");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Profile saved.")).toBeVisible();
  await page.evaluate(() => localStorage.removeItem("cineverse-city"));
  await page.reload();
  await expect(page.getByLabel("Phone")).toHaveValue("9876543210");
  await expect(page.getByLabel("Your city")).toHaveValue(/.+/);
  for (const path of ["/admin", "/vendor", "/admin/users"]) {
    await page.goto(path);
    await expect(page).toHaveURL("/");
  }
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("link", { name: "Log in" })).toBeVisible();
  await page.goto("/profile");
  await expect(page).toHaveURL("/login");
});

test("a wrong password is explained", async ({ page }) => {
  await logIn(page, "/login", "nobody@example.com", "wrong-password");
  await expect(page.getByRole("alert")).toContainText("don't match");
});

test("a vendor is rejected, applies again, is approved, suspended and reactivated", async ({ browser }) => {
  test.skip(!ADMIN_EMAIL, "Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD");
  const vendor = await (await browser.newContext()).newPage();
  const admin = await (await browser.newContext()).newPage();
  const email = newEmail("vendor");
  const business = `Lotus Talkies ${Date.now()}`;

  await register(vendor, "/vendor/register", email, "Arun Das");
  await expect(vendor).toHaveURL("/vendor/apply");
  await vendor.getByLabel("Phone").fill("+91 98765 43210");
  await vendor.getByLabel("Business or theatre name").fill(business);
  await vendor.getByLabel("Business address").fill("9 Lake View Road, Kochi 682001");
  await vendor
    .getByLabel("Verification documents")
    .setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hi") });
  await expect(vendor.getByText("notes.txt is not a PDF, JPG or PNG file.")).toBeVisible();
  await vendor.getByLabel("Verification documents").setInputFiles(PDF);
  await vendor.getByRole("button", { name: "Send application" }).click();
  await expect(vendor.getByRole("heading", { name: "Verification pending" })).toBeVisible();
  await vendor.goto("/vendor");
  await expect(vendor).toHaveURL("/vendor/status");

  await logIn(admin, "/login", ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(admin).toHaveURL("/admin");
  await admin.getByRole("link", { name: "Review applications" }).click();
  await admin.getByLabel("Search by business or email").fill(business);
  await admin.getByRole("button", { name: "Search" }).click();
  await admin.getByRole("link", { name: business }).click();

  const fileReply = admin.context().waitForEvent("response", (reply) => reply.url().includes("/object/sign/"));
  await admin.getByRole("button", { name: "licence.pdf" }).click();
  expect((await fileReply).status()).toBe(200);

  const decide = async (action: string, reason?: string) => {
    await admin.getByRole("button", { name: action, exact: true }).click();
    const dialog = admin.getByRole("dialog");
    if (reason) await dialog.getByLabel("Reason").fill(reason);
    await dialog.getByRole("button", { name: action, exact: true }).click();
    await expect(dialog).toBeHidden();
  };

  await decide("Reject", "The licence is not readable");
  await vendor.reload();
  await expect(vendor.getByRole("heading", { name: "Application not approved" })).toBeVisible();
  await expect(vendor.getByText("The licence is not readable")).toBeVisible();
  await vendor.getByLabel("Verification documents").setInputFiles(PDF);
  await vendor.getByRole("button", { name: "Send again" }).click();
  await expect(vendor.getByRole("heading", { name: "Verification pending" })).toBeVisible();

  await admin.reload();
  await decide("Approve");
  await vendor.reload();
  await expect(vendor).toHaveURL("/vendor");
  await expect(vendor.getByRole("heading", { name: business })).toBeVisible();

  await decide("Suspend", "Licence has expired");
  await vendor.reload();
  await expect(vendor).toHaveURL("/vendor/status");
  await expect(vendor.getByRole("heading", { name: "Access restricted" })).toBeVisible();
  await decide("Reactivate");
  await vendor.reload();
  await expect(vendor).toHaveURL("/vendor");
  await noAccessibilityProblems(admin);
});

test("an admin disables a customer, who is blocked at once", async ({ browser }) => {
  test.skip(!ADMIN_EMAIL, "Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD");
  const customer = await (await browser.newContext()).newPage();
  const admin = await (await browser.newContext()).newPage();
  const email = newEmail("blocked");
  await register(customer, "/register", email, "Blocked Person");
  await expect(customer.getByRole("link", { name: "Profile" })).toBeVisible();
  await logIn(admin, "/login", ADMIN_EMAIL, ADMIN_PASSWORD);
  await expect(admin).toHaveURL("/admin");
  await admin.goto(`/admin/users?search=${encodeURIComponent(email)}`);
  await admin.getByRole("button", { name: `Disable ${email}` }).click();
  await admin.getByRole("dialog").getByRole("button", { name: "Disable" }).click();
  await expect(admin.getByRole("button", { name: `Enable ${email}` })).toBeVisible();
  await customer.goto("/profile");
  await expect(customer.getByRole("heading", { name: "This account is disabled" })).toBeVisible();
});

test("public pages fit a phone, pass accessibility checks and show the project label", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  for (const path of ["/", "/login", "/register", "/vendor/login", "/vendor/register", "/reset-password", "/nope"]) {
    await page.goto(path);
    await expect(page.locator("main h1")).toBeVisible();
    await expect(page.getByText("Clone Hackathon Build – Educational Project.")).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, path).toBeLessThanOrEqual(0);
    await noAccessibilityProblems(page);
  }
});

test("losing the connection and a stopped backend are both explained", async ({ page, context }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: /Kochi/ })).toBeVisible();
  await context.setOffline(true);
  await expect(page.getByText("You're offline.")).toBeVisible();
  await context.setOffline(false);
  await expect(page.getByText("You're offline.")).toBeHidden();
  await page.route("**/api/v1/cities", (route) => route.abort());
  await page.reload();
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible({ timeout: 15_000 });
  await page.unroute("**/api/v1/cities");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("button", { name: /Kochi/ })).toBeVisible();
});
