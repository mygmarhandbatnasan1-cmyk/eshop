"""Capture report screenshots for the EShop project.

Run from the eshop directory while the dev server is on :8000:
    /usr/local/bin/python3.13 tools/capture_screenshots.py

The tool expects Playwright + Pillow in that interpreter and a Chrome install.
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screens"
OUT.mkdir(parents=True, exist_ok=True)


def load_all_images(page):
    """Force lazy images to load so full-page screenshots are complete."""
    page.evaluate(
        """async () => {
            document.querySelectorAll('img[loading="lazy"]').forEach(img => {
                img.loading = 'eager';
            });
            await Promise.all([...document.images].map(img =>
                img.complete ? null : new Promise(resolve => {
                    img.addEventListener('load', resolve, { once: true });
                    img.addEventListener('error', resolve, { once: true });
                })
            ));
        }"""
    )
    page.wait_for_timeout(250)


def shot(page, path, name, *, full=True, width=1440, height=1000, wait=None):
    page.set_viewport_size({"width": width, "height": height})
    page.goto(f"{BASE}{path}", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    if wait:
        page.wait_for_selector(wait, timeout=10000)
    load_all_images(page)
    page.screenshot(path=str(OUT / f"{name}-{width}.png"), full_page=full)
    print("captured", name, width, "full" if full else "fold")


def login(page, username, password):
    page.goto(f"{BASE}/accounts/login/", wait_until="networkidle")
    page.fill("input[name='username']", username)
    page.fill("input[name='password']", password)
    page.click("button[type='submit']")
    page.wait_for_load_state("networkidle")


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)

    # ---------------------------------------------------------------- public
    context = browser.new_context(device_scale_factor=1)
    page = context.new_page()

    shot(page, "/", "home", full=True)
    shot(page, "/", "home-fold", full=False, height=900)

    shot(page, "/shop/", "shop", wait=".product-card")
    shot(page, "/shop/", "shop-fold", full=False, height=900, wait=".product-card")
    shot(page, "/shop/samsung-galaxy-s25-ultra/", "product", wait=".product-section")

    # Assistant conversation with the catalogue fallback.
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto(f"{BASE}/assistant/", wait_until="networkidle")
    page.fill("#chat-message", "Чихэвч авахыг бодож байна")
    page.click(".chat-send")
    page.wait_for_selector(".chat-message.assistant")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=str(OUT / "assistant-1440.png"), full_page=True)
    print("captured assistant 1440 full")

    # Login as the demo customer, then cart → checkout → orders.
    login(page, "demo", "demo12345")
    page.goto(f"{BASE}/shop/sony-wh-1000xm6/", wait_until="networkidle")
    page.select_option("select[name='quantity']", "2")
    page.click("button[type='submit']:has-text('Сагсанд нэмэх')")
    page.wait_for_load_state("networkidle")
    shot(page, "/cart/", "cart", wait=".cart-list")
    shot(page, "/checkout/", "checkout", wait="#id_full_name")
    shot(page, "/orders/", "orders", wait=".orders-list")
    page.goto(f"{BASE}/orders/", wait_until="networkidle")
    import re
    hrefs = page.locator("a[href^='/orders/']").evaluate_all(
        "els => els.map(e => e.getAttribute('href'))"
    )
    detail_links = [h for h in hrefs if re.fullmatch(r"/orders/\d+/", h or "")]
    first_order = detail_links[0] if detail_links else None
    if first_order:
        shot(page, first_order, "order-detail", wait=".order-table")

    shot(page, "/register/", "register", wait="#id_username", full=False, height=900)
    context.close()

    # Login page in a clean context (so it shows the signed-out form).
    context = browser.new_context(device_scale_factor=1)
    page = context.new_page()
    shot(page, "/accounts/login/", "login", full=False, height=900)
    context.close()

    # ---------------------------------------------------------------- staff
    context = browser.new_context(device_scale_factor=1)
    page = context.new_page()
    login(page, "admin", "admin12345")
    shot(page, "/admin/store/product/", "admin-products", wait="#result_list")
    shot(page, "/products/new/", "product-form", wait="#id_name")
    context.close()

    # ------------------------------------------------------------ responsive
    for width, height in [(375, 812), (768, 1024)]:
        context = browser.new_context(
            device_scale_factor=1,
            viewport={"width": width, "height": height},
            is_mobile=(width < 500),
            has_touch=(width < 500),
        )
        page = context.new_page()
        shot(page, "/", f"home", width=width, height=height)
        shot(page, "/shop/", "shop", width=width, height=height, wait=".product-card")

        if width == 375:
            page.goto(f"{BASE}/", wait_until="networkidle")
            page.click(".navbar-toggler")
            page.wait_for_timeout(500)
            page.screenshot(path=str(OUT / "mobile-menu-375.png"))
            print("captured mobile menu")
        context.close()

    browser.close()
print("done:", OUT)
