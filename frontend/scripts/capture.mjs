import { chromium } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const output = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../../docs/screenshots",
);
await mkdir(output, { recursive: true });
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH || undefined,
});
try {
  for (const [name, viewport] of [
    ["desktop", { width: 1440, height: 1000 }],
    ["mobile", { width: 390, height: 844 }],
  ]) {
    const page = await browser.newPage({ viewport, deviceScaleFactor: 1 });
    await page.goto(
      new URL(
        "/?scenario=storm",
        process.env.APP_URL || "http://127.0.0.1:8000/",
      ).href,
    );
    await page.locator(".outcome h2").waitFor();
    await page.getByRole("slider").fill("2");
    try {
      await page.waitForFunction(
        () =>
          [...document.querySelectorAll(".leaflet-tile")].every(
            (tile) => tile.complete,
          ),
        null,
        { timeout: 20000 },
      );
    } catch {
      console.log(
        `${name}: basemap unavailable; capturing the actual fallback state.`,
      );
    }
    await page.evaluate(() => {
      document.activeElement?.blur();
      window.scrollTo(0, 0);
    });
    await page.screenshot({
      path: path.join(output, `${name}.png`),
      fullPage: true,
    });
    console.log(
      `${name}: ${await page.locator(".route-card").count()} routes; screenshot saved.`,
    );
    await page.close();
  }
} finally {
  await browser.close();
}
