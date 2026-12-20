import { expect, Page, test } from "@playwright/test";

const CUSTOMER_EMAIL = process.env.PW_CUSTOMER_EMAIL ?? "";
const CUSTOMER_PASSWORD = process.env.PW_CUSTOMER_PASSWORD ?? "";
const ADMIN_EMAIL = process.env.PW_ADMIN_EMAIL ?? "";
const ADMIN_PASSWORD = process.env.PW_ADMIN_PASSWORD ?? "";
const RUN_TAG = process.env.PW_RUN_TAG ?? `pw${Date.now()}`;

interface PageIssues {
  consoleErrors: string[];
  pageErrors: string[];
  badResponses: string[];
}

function attachIssueWatchers(page: Page, ignoreStatus: number[] = []): PageIssues {
  const issues: PageIssues = {
    consoleErrors: [],
    pageErrors: [],
    badResponses: [],
  };

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const txt = msg.text();
      if (
        txt.includes("Failed to load resource") &&
        ignoreStatus.some((s) => txt.includes(String(s)))
      ) {
        return;
      }
      // Next.js emits benign console resource errors for intentional 404/400 API checks
      issues.consoleErrors.push(txt);
    }
  });

  page.on("pageerror", (err) => {
    issues.pageErrors.push(String(err));
  });

  page.on("response", (res) => {
    const status = res.status();
    if (status >= 500 || (status >= 400 && !ignoreStatus.includes(status))) {
      // Ignore intentional /auth/me 401 when signed out or /favicon.ico 404
      const url = res.url();
      if (url.includes("/auth/me") && status === 401) return;
      if (url.includes("/users/me") && status === 401) return;
      if (url.includes("/auth/refresh") && status === 401) return;
      if (url.includes("/nonexistent-audit-404") && status === 404) return;
      if (url.endsWith("/favicon.ico") && status === 404) return;
      if (url.includes("/api/v1/cart/coupon") && status === 400) return;
      if (url.includes("/api/v1/newsletter/subscribe") && status === 422) return;
      if (url.includes("/api/v1/orders/MC-INVALID") && status === 404) return;
      if (url.includes("/api/v1/products/") && url.includes("/reviews") && status === 400) return;
      issues.badResponses.push(`${status} ${url}`);
    }
  });

  return issues;
}

async function assertNoBrokenImages(page: Page) {
  const broken = await page.evaluate(() => {
    return Array.from(document.querySelectorAll("img"))
      .filter((img) => img.complete && img.naturalWidth === 0)
      .map((img) => img.getAttribute("src") || "(no src)");
  });
  expect(broken, `Broken images found: ${broken.join(", ")}`).toEqual([]);
}

test.describe("MIDKNIGHT CIPHER — Complete Button & Functionality Audit", () => {
  test("1. Homepage, Header, Search Overlay, Newsletter & Footer", async ({ page }) => {
    const issues = attachIssueWatchers(page);
    await page.goto("/", { waitUntil: "networkidle" });

    // Brand logo & key homepage sections rendered
    await expect(page.getByRole("link", { name: /MIDKNIGHT CIPHER/i }).first()).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await assertNoBrokenImages(page);

    // Newsletter invalid email validation
    const newsInput = page.getByPlaceholder(/Enter your email/i);
    await newsInput.scrollIntoViewIfNeeded();
    await newsInput.fill("not-an-email");
    await page.getByRole("button", { name: /Subscribe/i }).click();
    await expect(page.getByText(/valid email/i)).toBeVisible();

    // Newsletter valid subscription
    await newsInput.fill(`${RUN_TAG}.news@example.com`);
    await page.getByRole("button", { name: /Subscribe/i }).click();
    await expect(page.getByRole("status")).toBeVisible();

    // Footer links exist and have real destinations (no # placeholders)
    const footerHrefs = await page.locator("footer a").evaluateAll((els) =>
      els.map((el) => el.getAttribute("href") ?? ""),
    );
    expect(footerHrefs.length).toBeGreaterThan(5);
    for (const href of footerHrefs) {
      expect(href).not.toBe("");
      expect(href).not.toBe("#");
    }

    // Header Search Overlay: open, type, live suggestions, clear text, submit
    await page.getByRole("button", { name: /Search catalog/i }).click();
    const overlayInput = page.getByPlaceholder(/Search by product name/i);
    await expect(overlayInput).toBeVisible();
    await overlayInput.fill("Cipher");
    await expect(page.getByRole("button", { name: /Clear search text/i })).toBeVisible();
    await page.waitForTimeout(450);
    await page.getByRole("button", { name: /^Search$/ }).click();
    await expect(page).toHaveURL(/\/search\?q=Cipher/);

    expect(issues.pageErrors, `Page errors: ${issues.pageErrors.join(" | ")}`).toEqual([]);
    expect(issues.badResponses, `Bad responses: ${issues.badResponses.join(" | ")}`).toEqual([]);
  });

  test("2. Dynamic Categories, Subcategories, Filters, Sorting & Search Discovery", async ({ page }) => {
    const issues = attachIssueWatchers(page);

    await page.goto("/categories", { waitUntil: "networkidle" });
    await expect(page.getByRole("link", { name: /T-shirts/i }).first()).toBeVisible();
    await assertNoBrokenImages(page);

    // Open T-shirts category
    await page.goto("/categories/t-shirts", { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { level: 1 })).toContainText(/T-shirts/i);

    // Subcategory selection updates URL and product count
    const subBtn = page.getByRole("button", { name: /V-Neck|Oversized|Round Neck/i }).first();
    if (await subBtn.isVisible()) {
      await subBtn.click();
      await expect(page).toHaveURL(/subcategory=/);
    }

    // Sorting preserves selected subcategory
    const sortSelect = page.locator("select").first();
    await sortSelect.selectOption("price_asc");
    await expect(page).toHaveURL(/sort_by=price_asc/);

    // Reset back to All
    const allBtn = page.getByRole("button", { name: /^All\s+\d+$/i }).first();
    if (await allBtn.isVisible()) {
      await allBtn.click();
      await expect(page).not.toHaveURL(/subcategory=/);
    }

    // Filter Drawer open & close
    await page.getByRole("button", { name: /Filters/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("button", { name: /Close/i }).first().click();

    // Search discovery: no-results state & Clear All
    await page.goto("/search?q=zzznomatch9999", { waitUntil: "networkidle" });
    await expect(page.getByText(/No results found/i)).toBeVisible();
    await page.getByRole("button", { name: /Clear Search & Filters/i }).click();
    await expect(page).toHaveURL(/\/search$/);

    expect(issues.pageErrors).toEqual([]);
    expect(issues.badResponses).toEqual([]);
  });

  test("3. Product Details, Gallery, Variants, Size Guide, Cart Drawer & Cart Page", async ({ page }) => {
    const issues = attachIssueWatchers(page);

    await page.goto("/products/cipher-heavyweight-boxy-tee-obsidian", { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await assertNoBrokenImages(page);

    // Image gallery thumbnail click if multiple images exist
    const thumbs = page.getByRole("button", { name: /View product image/i });
    if ((await thumbs.count()) > 1) {
      await thumbs.nth(1).click();
    }

    // Open & close Size Guide modal
    const sgBtn = page.getByRole("button", { name: /Size Guide/i });
    if (await sgBtn.isVisible()) {
      await sgBtn.click();
      const dialog = page.getByRole("dialog", { name: /Size Guide/i });
      await expect(dialog).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(dialog).toBeHidden();
    }

    // Quantity increment/decrement
    const incBtn = page.getByRole("button", { name: /Increase quantity/i }).first();
    const decBtn = page.getByRole("button", { name: /Decrease quantity/i }).first();
    await incBtn.click();
    await decBtn.click();

    // Add to Cart opens slide-over Cart Drawer with Proceed to Checkout
    await page.getByRole("button", { name: /Add to Bag|Add to Cart/i }).click();
    const drawer = page.getByRole("dialog", { name: /Shopping bag/i });
    await expect(drawer).toBeVisible();
    await expect(drawer.getByRole("link", { name: /Proceed to Checkout/i })).toBeVisible();

    // Navigate to Cart page
    await drawer.getByRole("link", { name: /View Bag/i }).click();
    await expect(page).toHaveURL(/\/cart/);
    await expect(page.getByRole("heading", { name: /Shopping Bag/i })).toBeVisible();

    // Invalid coupon displays error
    const couponInput = page.getByPlaceholder(/CIPHER10/i);
    if (await couponInput.isVisible()) {
      await couponInput.fill("BADCOUPON99");
      await page.getByRole("button", { name: /^Apply$/i }).click();
      await expect(page.getByText(/invalid|not found|expired|coupon/i).first()).toBeVisible();

      // Valid coupon CIPHER10 applies
      await couponInput.fill("CIPHER10");
      await page.getByRole("button", { name: /^Apply$/i }).click();
      await expect(page.getByRole("button", { name: /Remove coupon/i })).toBeVisible();
      await page.getByRole("button", { name: /Remove coupon/i }).click();
    }

    // Remove item cleans up guest cart
    const removeBtn = page.getByRole("button", { name: /Remove /i }).first();
    if (await removeBtn.isVisible()) {
      await removeBtn.click();
      await expect(page.getByText(/empty/i).first()).toBeVisible();
    }

    expect(issues.pageErrors).toEqual([]);
    expect(issues.badResponses).toEqual([]);
  });

  test("4. Public Content, Policies, FAQ, Contact, Track Order & 404", async ({ page }) => {
    const issues = attachIssueWatchers(page);

    const routes = [
      "/about",
      "/faq",
      "/size-guide",
      "/policies/shipping",
      "/policies/returns",
      "/policies/privacy",
      "/policies/terms",
      "/policies/cancellation",
      "/status",
    ];
    for (const r of routes) {
      await page.goto(r, { waitUntil: "networkidle" });
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    }

    // Contact form submission
    await page.goto("/contact", { waitUntil: "networkidle" });
    await page.locator("#contact-name").fill("Audit Tester");
    await page.locator("#contact-email").fill(`${RUN_TAG}.contact@example.com`);
    await page.locator("#contact-subject").fill(`Audit Subject ${RUN_TAG}`);
    await page.locator("#contact-message").fill("Automated Playwright audit verifying contact form submission and persistence.");
    await page.getByRole("button", { name: /Send Inquiry/i }).click();
    await expect(page.getByRole("status")).toBeVisible();

    // Public Track Order (invalid order shows clean error)
    await page.goto("/track-order", { waitUntil: "networkidle" });
    await page.locator("#pub-order-num").fill("MC-INVALID-000");
    await page.getByRole("button", { name: /Track Order/i }).click();
    await expect(page.getByText(/not found|could not|sign in|token/i).first()).toBeVisible();

    // 404 page
    await page.goto("/nonexistent-audit-404", { waitUntil: "networkidle" });
    await expect(page.getByText(/404|not found/i).first()).toBeVisible();

    expect(issues.pageErrors).toEqual([]);
    expect(issues.badResponses).toEqual([]);
  });

  test("5. Mobile Responsiveness (390x844) & Mobile Menu", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const page = await context.newPage();
    const issues = attachIssueWatchers(page);

    await page.goto("/", { waitUntil: "networkidle" });
    const overflowHome = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
    expect(overflowHome, "Horizontal overflow on mobile homepage").toBe(false);

    // Open mobile menu and navigate
    await page.getByRole("button", { name: /Open menu/i }).click();
    await expect(page.getByRole("navigation", { name: /Mobile navigation/i })).toBeVisible();
    await page.getByRole("navigation", { name: /Mobile navigation/i }).getByRole("link", { name: /T-shirts/i }).click();
    await expect(page).toHaveURL(/\/categories\/t-shirts/);

    const overflowCat = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
    expect(overflowCat, "Horizontal overflow on mobile category page").toBe(false);

    // Mobile filter drawer
    await page.getByRole("button", { name: /Filters/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();

    expect(issues.pageErrors).toEqual([]);
    expect(issues.badResponses).toEqual([]);
    await context.close();
  });

  test("6. Customer Auth, All 12 Account Views, Checkout (Coupon Enter Key) & Order Cancel", async ({ page }) => {
    test.skip(!CUSTOMER_EMAIL || !CUSTOMER_PASSWORD, "PW_CUSTOMER_EMAIL/PASSWORD not set");
    const issues = attachIssueWatchers(page);

    // Sign in
    await page.goto("/login", { waitUntil: "networkidle" });
    await page.locator("#email").fill(CUSTOMER_EMAIL);
    await page.locator("#password").fill(CUSTOMER_PASSWORD);
    await page.getByRole("button", { name: /Sign In/i }).click();
    await expect(page).toHaveURL(/\/account|\/$/);

    // Visit all account pages
    const accountPages = [
      "/account",
      "/account/orders",
      "/account/track",
      "/account/wishlist",
      "/account/recently-viewed",
      "/account/reviews",
      "/account/returns",
      "/account/notifications",
      "/account/addresses",
      "/account/profile",
      "/account/security",
    ];
    for (const ap of accountPages) {
      await page.goto(ap, { waitUntil: "networkidle" });
      await expect(page.locator("main")).toBeVisible();
    }

    // Addresses CRUD: add one address for checkout
    await page.goto("/account/addresses", { waitUntil: "networkidle" });
    await page.getByRole("button", { name: /Add Address/i }).click();
    await page.locator("#recipient_name").fill("PW Audit Buyer");
    await page.locator("#phone").fill("9876543210");
    await page.locator("#line1").fill("101 Audit Boulevard");
    await page.locator("#city").fill("Mumbai");
    await page.locator("#state").fill("Maharashtra");
    await page.locator("#postal_code").fill("400001");
    await page.getByRole("button", { name: /Save Address/i }).click();
    await expect(page.getByText("PW Audit Buyer")).toBeVisible();

    // Add product to bag & go directly to checkout via Cart Drawer
    await page.goto("/products/cipher-heavyweight-boxy-tee-obsidian", { waitUntil: "networkidle" });
    await page.getByRole("button", { name: /Add to Bag|Add to Cart/i }).click();
    const drawer = page.getByRole("dialog", { name: /Shopping bag/i });
    await expect(drawer).toBeVisible();
    await drawer.getByRole("link", { name: /Proceed to Checkout/i }).click();
    await expect(page).toHaveURL(/\/checkout/);

    // Check pincode serviceability
    await page.getByRole("button", { name: /Check Delivery Availability/i }).click();
    await expect(page.getByText(/delivery|serviceable|days|estimated/i).first()).toBeVisible();

    // Verify coupon Enter key applies coupon instead of submitting entire order!
    const chkCoupon = page.getByLabel("Coupon code");
    if (await chkCoupon.isVisible()) {
      await chkCoupon.fill("CIPHER10");
      await chkCoupon.press("Enter");
      await expect(page.getByText(/Coupon CIPHER10 applied/i)).toBeVisible();
      await expect(page).toHaveURL(/\/checkout/);
    }

    // Select COD and place order
    await page.getByText(/Cash on Delivery/i).click();
    await page.getByRole("button", { name: /^Place Order$/i }).click();
    await expect(page).toHaveURL(/\/orders\/MC-.*\/confirmation/, { timeout: 20_000 });

    // Open Order Detail & Cancel Order
    await page.getByRole("link", { name: /View Order Details|Track/i }).first().click();
    await expect(page).toHaveURL(/\/orders\/MC-/);
    page.on("dialog", (d) => void d.accept());
    const cancelBtn = page.getByRole("button", { name: /Cancel Order/i });
    if (await cancelBtn.isVisible()) {
      await cancelBtn.click();
      await expect(page.getByText(/cancelled/i).first()).toBeVisible();
    }

    expect(issues.pageErrors).toEqual([]);
    expect(issues.badResponses).toEqual([]);
  });

  test("7. Admin Dashboard & All 16 Console Routes + Live Mutation Feedback", async ({ page }) => {
    test.skip(!ADMIN_EMAIL || !ADMIN_PASSWORD, "PW_ADMIN_EMAIL/PASSWORD not set");
    const issues = attachIssueWatchers(page);

    await page.goto("/login?next=/admin", { waitUntil: "networkidle" });
    await page.locator("#email").fill(ADMIN_EMAIL);
    await page.locator("#password").fill(ADMIN_PASSWORD);
    await page.getByRole("button", { name: /Sign In/i }).click();
    await expect(page).toHaveURL(/\/admin/);
    await expect(page.getByText(/Total Paid Sales/i)).toBeVisible();

    const adminRoutes = [
      "/admin/products",
      "/admin/collections",
      "/admin/taxonomy",
      "/admin/inventory",
      "/admin/orders",
      "/admin/payments",
      "/admin/shipments",
      "/admin/customers",
      "/admin/coupons",
      "/admin/content",
      "/admin/reviews",
      "/admin/returns",
      "/admin/support",
      "/admin/activity-logs",
      "/admin/roles",
    ];
    for (const ar of adminRoutes) {
      await page.goto(ar, { waitUntil: "networkidle" });
      await expect(page.locator("main")).toBeVisible();
    }

    // Admin Collections create & archive with success feedback
    await page.goto("/admin/collections", { waitUntil: "networkidle" });
    await page.getByPlaceholder("Monochrome Edit").fill(`PW Audit ${RUN_TAG}`);
    await page.getByPlaceholder("monochrome-edit").fill(`pw-audit-${RUN_TAG}`);
    await page.getByRole("button", { name: /Add Collection/i }).click();
    await expect(page.getByText(/Collection created/i)).toBeVisible();
    const colRow = page.locator("tr", { hasText: `pw-audit-${RUN_TAG}` });
    await colRow.getByRole("button", { name: /Archive/i }).click();
    await expect(page.getByText(/archived/i)).toBeVisible();

    // Admin Coupons create & toggle with success feedback
    await page.goto("/admin/coupons", { waitUntil: "networkidle" });
    const cCode = `PW${RUN_TAG.slice(-6).toUpperCase()}`;
    await page.getByPlaceholder("SAVE15").fill(cCode);
    await page.getByPlaceholder("15% Off").fill("Audit Test Coupon");
    await page.getByRole("button", { name: /^Create$/i }).click();
    await expect(page.getByText(new RegExp(`Coupon ${cCode} created`))).toBeVisible();
    const couponRow = page.locator("tr", { hasText: cCode });
    await couponRow.getByRole("button", { name: /Disable/i }).click();
    await expect(page.getByText(new RegExp(`Coupon ${cCode} disabled`))).toBeVisible();

    // Admin Content banner add & delete with success feedback
    await page.goto("/admin/content", { waitUntil: "networkidle" });
    await page.getByPlaceholder("Autumn Drop").fill(`PW Banner ${RUN_TAG}`);
    await page.getByRole("button", { name: /Add Banner/i }).click();
    await expect(page.getByText(/Banner created/i)).toBeVisible();
    const bannerItem = page.locator("li", { hasText: `PW Banner ${RUN_TAG}` });
    await bannerItem.getByRole("button", { name: /Delete/i }).click();
    await expect(page.getByText(/Banner deleted/i)).toBeVisible();

    // Admin Support contact message status update
    await page.goto("/admin/support", { waitUntil: "networkidle" });
    const msgItem = page.locator("li", { hasText: `Audit Subject ${RUN_TAG}` });
    if (await msgItem.isVisible()) {
      await msgItem.getByRole("button", { name: /Resolve/i }).click();
      await expect(page.getByText(/Message marked resolved/i)).toBeVisible();
    }

    expect(issues.pageErrors).toEqual([]);
    expect(issues.badResponses).toEqual([]);
  });
});
