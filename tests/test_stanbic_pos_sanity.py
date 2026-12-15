"""
Sanity smoke test for the Littlefish full-suite POS app (Stanbic flavor)
on a connected PAX A920Pro terminal.

Covers the same ground as the 2026-12-15 Stanbic Eswatini manual QA pass:
navigation + screen-load checks for every flow in the "General regression"
section of the published test script (see:
https://claude.ai/artifact/7nYWUmydDfVE1sSSGBixp4), PLUS a couple of the
known AIE-2090 defect areas as smoke-level checks (not full repro assertions
- that's still a manual/exploratory job, see the test script artifact).

WHY APPIUM, NOT PLAYWRIGHT:
This is a native Android (Flutter) app running on a physical PAX terminal,
not a web page - Playwright only drives browsers/Electron, it cannot attach
to a native Android UI. Appium + UiAutomator2 is the equivalent tool here.
Locators below use ACCESSIBILITY_ID, which matches this app's Flutter
`semanticsIdentifier` (exposed to Android as content-desc) - the same ids
the lf-device MCP tooling used during manual testing. Locators marked
"(confirmed live)" were read directly off the connected device in this
session; the rest are taken from the QA notes/report and should be
re-confirmed against the live widget tree before you trust them in CI.

SAFE BY DEFAULT:
This script only navigates and asserts screens load - it does not complete
a real sale, delete a product/customer, or close a batch, because those
mutate real catalog/terminal data. Set RUN_DESTRUCTIVE=1 to opt into the
one optional end-to-end cash-sale test, and only against a store/catalog
you're OK writing real data into.

Setup:
    pip install Appium-Python-Client pytest
    appium                      # Appium server running on localhost:4723
    adb devices                 # confirm the PAX terminal shows up, e.g. 1851626263

Run:
    DEVICE_UDID=1851626263 pytest test_stanbic_pos_sanity.py -v
    RUN_DESTRUCTIVE=1 DEVICE_UDID=1851626263 pytest test_stanbic_pos_sanity.py -v -k destructive
"""

import os
import time

import pytest
from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

APPIUM_SERVER = os.environ.get("APPIUM_SERVER", "http://127.0.0.1:4723")
DEVICE_UDID = os.environ.get("DEVICE_UDID", "1851626263")  # PAX A920Pro used in the Eswatini pass
APP_PACKAGE = os.environ.get(
    "APP_PACKAGE", "africa.littlefishapp.stanbic.pax.dev"
)  # shared Stanbic PAX build - tenant (Zambia/Malawi/Eswatini/Botswana) is set server-side at login
WAIT_SECONDS = 15
RUN_DESTRUCTIVE = os.environ.get("RUN_DESTRUCTIVE") == "1"


# ---------------------------------------------------------------------------
# Locators - Flutter semanticsIdentifier (== Android content-desc)
# ---------------------------------------------------------------------------

HOME = {
    # confirmed live, 2026-12-15, this session
    "welcome_banner": "Welcome to\nStanbic Bank\nEswatini",
    "purchase": "Purchase",
    "catalog_sale": "Catalog sale",
    "transactions": "Transactions",
    "close_batch": "Close batch",
    "device_details": "Device details",
    "update_parameters": "Update parameters",
    "print_last_receipt": "Print last receipt",
    "reprint_batch": "Reprint batch",
    "balance_enquiry": "Balance enquiry",
}

MENU_SCREEN = {
    # confirmed live, 2026-12-15, this session (opened by BOTTOM_NAV["menu_tab"])
    "run_the_business_tile": "Run the business navigation item",
    "reports_tile": "Reports navigation item",
    "settings_tile": "Settings navigation item",
    "close": "Close menu",
}

NAV_DRAWER = {
    # confirmed live, 2026-12-15, this session - reached via menu_tab, then
    # MENU_SCREEN["run_the_business_tile"]
    "run_the_business_header": "Your products, stock, customers, team and the tools that keep the day running.",
    "user_management": "User Management, Who can sign in, and what they can do",
    "customers": "Customers, Who buys from you",
    "stock": "Stock, What is in stock and running low",
    "products": "Products",
    "categories": "Categories",
}

SELL_SHEET = {
    # confirmed live, 2026-12-15, this session (Sell tab sheet)
    "header": "Take sales, send payment links and invoices, and keep track of orders.",
    "sell": "Sell, Ring up a sale at the till",
    "payment_links": "Payment Links, Send a link, get paid",
    "orders": "Orders, Everything bought, in one list",
    "invoices": "Invoices",  # ambiguous: matches BOTH the "Invoices" section header
                              # and the actual row below it - see tap_invoices_row()
    "quotations": "Quotations",
}

# "Invoices" row center, relative to the Sell sheet layout confirmed live
# this session (720x1344 device points) - the accessibility id "Invoices"
# matches two nodes (a section header + the tappable row), so this flow
# taps by position instead of by accessibility id.
INVOICES_ROW_COORD = (360, 738)

BOTTOM_NAV = {
    # confirmed live, 2026-12-15, this session (home screen bottom tabs)
    "sell_tab": "Sell tab\nSell",
    "run_the_business_tab": "Run the business tab\nRun the business",
    "grow_tab": "Grow tab\nGrow",
    "menu_tab": "Menu tab, selected\nMenu",
}

# Taken from the published QA report / memory, not re-confirmed live this
# session - verify against the widget tree before relying on these in CI.
REPORTS = {
    "overview_tab": "Overview",
    "financial_statements_tab": "Financial statements",
}
QUOTATIONS_SCREEN = {
    "new_quotation": "New quotation",
}
CATALOG_SALE_SCREEN = {
    "library_tab": "Library",
    "search_tab": "Search",
    "cart": "Cart",
}


@pytest.fixture(scope="module")
def driver():
    options = UiAutomator2Options()
    options.udid = DEVICE_UDID
    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"
    options.app_package = APP_PACKAGE
    options.no_reset = True  # keep the existing login session - do NOT reinstall/reset
    options.auto_launch = False  # app is already running/logged in on the terminal
    options.new_command_timeout = 300

    drv = webdriver.Remote(APPIUM_SERVER, options=options)
    drv.activate_app(APP_PACKAGE)
    time.sleep(2)
    go_home(drv)  # settle to the POS home screen regardless of where the app was left
    yield drv
    drv.quit()


def wait_for(driver, semantics_id, timeout=WAIT_SECONDS):
    return WebDriverWait(driver, timeout).until(
        lambda d: d.find_element(AppiumBy.ACCESSIBILITY_ID, semantics_id)
    )


def visible(driver, semantics_id, timeout=WAIT_SECONDS):
    try:
        wait_for(driver, semantics_id, timeout)
        return True
    except TimeoutException:
        return False


def tap(driver, semantics_id, timeout=WAIT_SECONDS):
    el = wait_for(driver, semantics_id, timeout)
    el.click()


def tap_coord(driver, x, y):
    """Tap a screen position directly (mobile: clickGesture) - for rows
    that share an accessibility id with another element, see
    INVOICES_ROW_COORD. Appium's W3C pointer-action API differs enough
    across Selenium versions to be brittle here, so this uses Appium's own
    mobile gesture command instead."""
    driver.execute_script("mobile: clickGesture", {"x": x, "y": y})


def go_home(driver):
    """
    Return to the true POS home screen (the one with the Purchase/Catalog
    sale/... grid) between tests - closing any open sheet/drawer first,
    since `back()` alone doesn't reliably dismiss them on this app.
    """
    for _ in range(5):
        if visible(driver, HOME["welcome_banner"], timeout=2):
            return
        closed = False
        for close_id in ("Close menu", "X"):
            if visible(driver, close_id, timeout=1):
                try:
                    tap(driver, close_id, timeout=2)
                    closed = True
                    break
                except TimeoutException:
                    pass
        if not closed:
            try:
                driver.back()
            except Exception:
                pass
        time.sleep(0.5)
    # last resort: relaunch
    driver.activate_app(APP_PACKAGE)
    time.sleep(1)
    assert visible(driver, HOME["welcome_banner"], timeout=10), (
        "Could not get back to the POS home screen between tests"
    )


# ---------------------------------------------------------------------------
# 0. App launches and tenant branding is correct
# ---------------------------------------------------------------------------

def test_home_screen_loads(driver):
    assert visible(driver, HOME["welcome_banner"]), (
        "Home/welcome banner not found - confirm the app is logged in and "
        "showing the expected tenant (branding, not package name, is the "
        "source of truth across this shared Stanbic PAX build)."
    )
    for key in ("purchase", "catalog_sale", "transactions", "close_batch", "device_details"):
        assert visible(driver, HOME[key], timeout=5), f"Home action '{key}' missing"


# ---------------------------------------------------------------------------
# 1. Device details (R8)
# ---------------------------------------------------------------------------

def test_device_details_opens(driver):
    go_home(driver)
    tap(driver, HOME["device_details"])
    time.sleep(1)
    # Just confirm navigation happened (home banner no longer on screen).
    assert not visible(driver, HOME["welcome_banner"], timeout=3)
    go_home(driver)


# ---------------------------------------------------------------------------
# 2. Sell sheet: Catalog sale / Payment Links / Orders / Invoices / Quotations
#    (R1, R2, R3, R5)
# ---------------------------------------------------------------------------

def test_sell_sheet_lists_all_entries(driver):
    go_home(driver)
    tap(driver, BOTTOM_NAV["sell_tab"])
    assert visible(driver, SELL_SHEET["sell"])
    assert visible(driver, SELL_SHEET["payment_links"])
    assert visible(driver, SELL_SHEET["orders"])
    assert visible(driver, SELL_SHEET["invoices"])
    assert visible(driver, SELL_SHEET["quotations"])
    go_home(driver)


def test_catalog_sale_screen_opens(driver):
    go_home(driver)
    tap(driver, HOME["catalog_sale"])
    time.sleep(1)
    assert not visible(driver, HOME["welcome_banner"], timeout=3), "Catalog sale did not open"
    go_home(driver)


def test_payment_links_screen_opens(driver):
    go_home(driver)
    tap(driver, BOTTOM_NAV["sell_tab"])
    tap(driver, SELL_SHEET["payment_links"])
    time.sleep(1)
    assert not visible(driver, SELL_SHEET["header"], timeout=3), "Payment Links did not open"
    go_home(driver)


def test_quotations_screen_opens(driver):
    go_home(driver)
    tap(driver, BOTTOM_NAV["sell_tab"])
    tap(driver, SELL_SHEET["quotations"])
    time.sleep(1)
    assert not visible(driver, SELL_SHEET["header"], timeout=3), "Quotations did not open"
    go_home(driver)


def test_invoices_screen_opens(driver):
    go_home(driver)
    tap(driver, BOTTOM_NAV["sell_tab"])
    wait_for(driver, SELL_SHEET["header"])  # make sure the sheet is open before tapping by position
    tap_coord(driver, *INVOICES_ROW_COORD)
    time.sleep(1)
    assert not visible(driver, SELL_SHEET["header"], timeout=3), "Invoices did not open"
    go_home(driver)


# ---------------------------------------------------------------------------
# 3. Run the business: User Management (R7) / Customers (R9)
# ---------------------------------------------------------------------------

def open_run_the_business(driver):
    """menu_tab -> Menu screen -> 'Run the business' tile -> drawer with
    User Management / Customers / Stock / Products / Categories."""
    tap(driver, BOTTOM_NAV["menu_tab"])
    tap(driver, MENU_SCREEN["run_the_business_tile"])
    wait_for(driver, NAV_DRAWER["run_the_business_header"])


def test_user_management_screen_opens(driver):
    go_home(driver)
    open_run_the_business(driver)
    tap(driver, NAV_DRAWER["user_management"])
    time.sleep(1)
    assert not visible(driver, NAV_DRAWER["run_the_business_header"], timeout=3), (
        "User Management did not open"
    )
    go_home(driver)


def test_customers_screen_opens(driver):
    """
    Covers R9 + is the entry point for the AIE-2622/2623/2627 defect checks
    in the published test script (verify manually - this is a smoke/
    navigation check only; the Customers drawer nav is known-intermittent,
    see 'traps' in the test script - retry once if it bounces back.
    """
    go_home(driver)
    open_run_the_business(driver)
    try:
        tap(driver, NAV_DRAWER["customers"])
    except TimeoutException:
        # known-intermittent nav glitch - retry once
        go_home(driver)
        open_run_the_business(driver)
        tap(driver, NAV_DRAWER["customers"])
    time.sleep(1)
    assert not visible(driver, NAV_DRAWER["run_the_business_header"], timeout=3), (
        "Customers did not open"
    )
    go_home(driver)


# ---------------------------------------------------------------------------
# 4. Reports (R6) - locators NOT confirmed live this session, verify first
# ---------------------------------------------------------------------------

def test_reports_screen_opens(driver):
    go_home(driver)
    tap(driver, BOTTOM_NAV["menu_tab"])
    tap(driver, MENU_SCREEN["reports_tile"])
    time.sleep(1)
    assert not visible(driver, HOME["welcome_banner"], timeout=3), "Reports did not open"
    go_home(driver)


# ---------------------------------------------------------------------------
# 5. Optional, destructive: one real end-to-end cash sale (R1/R4)
#    Only runs with RUN_DESTRUCTIVE=1 - writes a real transaction.
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not RUN_DESTRUCTIVE, reason="set RUN_DESTRUCTIVE=1 to run (writes a real sale)")
def test_destructive_catalog_sale_cash_end_to_end(driver):
    go_home(driver)
    tap(driver, HOME["catalog_sale"])
    time.sleep(1)
    # NOTE: product-tap and payment-method locators were not captured live
    # this session (would require picking a specific real product) - fill
    # these in against the live widget tree before enabling this test.
    raise NotImplementedError(
        "Fill in the real product tile / Cash payment locators from the "
        "live widget tree before enabling this destructive test."
    )
