import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

async function example(page) {
  await page.getByRole("button", { name: "Try example trip" }).click();
  await expect(
    page.getByRole("heading", {
      name: "Route 2 recommended",
    }),
  ).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  // Route/risk tests must not depend on an external tile server being available.
  await page.route("https://tile.openstreetmap.org/**", (route) =>
    route.abort(),
  );
  await page.goto("/");
});

test("complete example, route selection, checkpoint details, and local heatmap", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await example(page);
  await expect(page.locator(".route-card")).toHaveCount(3);
  await expect(page.locator(".route-card.active")).toContainText("Route 2");
  await expect(page.getByRole("slider")).toBeEnabled();
  const requests = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/")) requests.push(request.url());
  });
  const slider = page.getByRole("slider");
  await slider.fill("48");
  await expect(page.locator("output")).toHaveText("+48h");
  await expect(
    page.getByRole("heading", {
      name: "Route 2 recommended",
    }),
  ).toBeVisible();
  await page.getByRole("switch", { name: "Heatmap" }).uncheck();
  await expect(slider).toBeDisabled();
  await page.locator(".route-card").filter({ hasText: "Route 1" }).click();
  await page.getByRole("button", { name: "View Route 1 checkpoints" }).click();
  await expect(page.locator("#checkpoint-table")).toBeVisible();
  await expect(page.locator("#checkpoint-table tbody tr")).not.toHaveCount(0);
  expect(requests).toHaveLength(0);
  expect(errors).toEqual([]);
});

test("invalid inputs explain the problem and keep the last comparison", async ({
  page,
}) => {
  await page
    .getByRole("button", { name: "Compare routes", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText(
    "Enter both an origin and a destination",
  );
  await example(page);
  await page.getByLabel("Cargo weight").fill("-1");
  await page
    .getByRole("button", { name: "Compare routes", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText("Enter a load above");
  await expect(page.locator(".route-card")).toHaveCount(3);
});

test("ambiguous locations, swapping, and a provider error", async ({
  page,
}) => {
  await page.route("**/api/places/**", (route) =>
    route.fulfill({
      json: {
        places: [
          { label: "Springfield, Illinois", lat: 39.78, lon: -89.64 },
          { label: "Springfield, Missouri", lat: 37.2, lon: -93.29 },
        ],
      },
    }),
  );
  await page.getByLabel("Origin", { exact: true }).fill("Springfield");
  await page.getByLabel("Destination", { exact: true }).fill("Denver");
  await page
    .getByRole("button", { name: "Swap origin and destination" })
    .click();
  await expect(page.getByLabel("Origin", { exact: true })).toHaveValue(
    "Denver",
  );
  await page
    .getByRole("button", { name: "Compare routes", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText(
    "Choose the matching location",
  );
  await page
    .getByLabel("Confirm origin")
    .selectOption({ label: "Springfield, Illinois" });
  await page
    .getByLabel("Confirm destination")
    .selectOption({ label: "Springfield, Missouri" });
  await page.route("**/api/plan/", (route) =>
    route.fulfill({
      status: 502,
      json: { error: "Routing is unavailable. Try again shortly." },
    }),
  );
  await page
    .getByRole("button", { name: "Compare routes", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText("Routing is unavailable");
  await expect(
    page.getByRole("button", { name: "Compare routes", exact: true }),
  ).toBeEnabled();
});

test("unavailable forecasts exclude routes and never appear as low risk", async ({
  page,
}) => {
  await page.route("**/api/plan/", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    data.recommended = null;
    data.leastBad = null;
    for (const option of data.routes) {
      option.summary = {
        riskMiles: [0, 0, 0, 0, 0],
        unknownMiles: option.mile,
        averageRisk: null,
        worst: null,
      };
      for (const point of option.points)
        Object.assign(point, {
          risk: null,
          weather: null,
          heat: Array(49).fill(null),
        });
    }
    await route.fulfill({ json: data });
  });
  await page.getByRole("button", { name: "Try example trip" }).click();
  await expect(
    page.getByRole("heading", {
      name: "Forecast coverage is incomplete.",
    }),
  ).toBeVisible();
  await expect(page.locator(".route-status.incomplete")).toHaveCount(3);
  await expect(page.locator(".detail-metrics")).toContainText("Unknown");
  await expect(page.locator(".detail-metrics")).toContainText("Unavailable");
});

test("CSV identifies simulation and print includes selected checkpoints", async ({
  page,
}) => {
  await example(page);
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export checkpoints" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("haulweather-example-route-2.csv");
  const stream = await download.createReadStream();
  const chunks = [];
  for await (const chunk of stream) chunks.push(chunk);
  const csv = Buffer.concat(chunks).toString("utf8");
  expect(csv).toContain('"SIMULATED","2"');
  expect(csv).toContain('"ETA (UTC)"');
  await page.emulateMedia({ media: "print" });
  await expect(page.locator("#checkpoint-table")).toBeVisible();
  await expect(page.locator(".planning-note")).toBeVisible();
  await expect(page.locator(".sidebar")).toBeHidden();
});

test("layout fits the viewport and has no automated WCAG A/AA violations", async ({
  page,
}) => {
  const audit = () =>
    new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
  expect((await audit()).violations).toEqual([]);
  await example(page);
  await page.getByRole("button", { name: "View Route 2 checkpoints" }).click();
  await page.locator(".risk-rules summary").click();
  expect((await audit()).violations).toEqual([]);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

test("recorded weather, route resampling and closure replay", async ({
  page,
}) => {
  await page.goto("/?scenario=storm");
  await expect(
    page.getByText("Storm replay · April 2024", { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("slider")).toBeEnabled();
  const slider = page.getByRole("slider");
  await slider.fill("1");
  await expect(page.getByTitle("Estimated truck position")).toBeVisible();
  const post = page.waitForRequest(
    (r) => r.url().endsWith("/api/plan/") && r.method() === "POST",
  );
  await page.getByRole("button", { name: "50 mi", exact: true }).click();
  expect((await post).postDataJSON().routeSet).toBeTruthy();
  await expect(page.locator(".result-context")).toContainText("50 mi");
  await page.getByRole("button", { name: "Closure replay" }).click();
  await expect(
    page.getByRole("heading", { name: "No safe route at this departure time" }),
  ).toBeVisible();
  await expect(page.locator(".route-status.no-travel")).toHaveCount(3);
});
