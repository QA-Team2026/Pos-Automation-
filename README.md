# Pos-Automation-

Two test suites for the Littlefish full-suite POS app (Stanbic flavor),
driving a connected physical PAX terminal: an Appium/pytest suite (original)
and a Maestro suite (newer, recommended for this app - see "Why Maestro" below).

## Why Maestro, not just Appium

This is a native Android (Flutter) app running on a physical PAX terminal.
Appium + UiAutomator2 works, but `littlefish_mobile_mono_repo`'s own
`.claude/agents/testing-engineer.md` explicitly recommends Maestro-style
semanticsIdentifier-based flows for on-device journeys on this legacy app -
no server/session management, plain YAML flows, built-in retries. Both
suites currently target the same locators (Flutter `semanticsIdentifier`,
exposed to Android as content-desc) and cover the same ground; the Appium
suite is kept working and untouched.

## What's covered

Both `tests/test_stanbic_pos_sanity.py` (Appium) and `maestro/flows/`
(Maestro) are navigation/screen-load sanity suites, not full functional
regressions. The Maestro suite (26 flows) is the more thorough of the two,
following an exploratory pass over the whole app (see "Exploratory findings"
below) - it confirms every core flow opens, and goes deeper into several:

- Home grid: Purchase, Catalog sale (+ Keypad/Library tab switch + category
  filter chips), Transactions, Close batch (+ explicit confirm-sheet cancel),
  Device details (full read-only field set), Update parameters (+ manager-PIN
  dialog), Print last receipt (+ manager-PIN dialog, confirmed no print on
  cancel), Reprint batch (+ confirm-sheet cancel, confirmed no print on
  cancel) - **Balance enquiry moved to opt-in, see below**
- Sell sheet → Sell (till), Catalog sale, Payment Links, Orders, Invoices,
  Quotations
- Run the business → User Management, Customers (+ Add Customer form,
  opened/cancelled without saving), Products, Categories, Stock
- Settings (navigation only - logout is opt-in, see below)
- Reports
- Full Menu screen content (store switcher, Create dropdown, Sign out link -
  asserted present, never tapped)
- Bottom-nav tabs: Sell, Run the business, Grow, Menu

The Maestro suite separates out anything with a real physical or data side
effect into `maestro/flows_destructive/` (balance enquiry, close-batch
confirm, logout, real cash sale) - **none of these run by default**, see that
directory's own README. This is the Maestro equivalent of the Appium suite's
`RUN_DESTRUCTIVE=1` gate below.

One destructive end-to-end cash-sale test is included in the Appium suite but
skipped by default (`RUN_DESTRUCTIVE=1` to opt in) — it writes a real
transaction and needs a real product locator filled in first.

### Exploratory findings worth knowing about

From manually walking the live app screen-by-screen (not just reading code):

- **"Balance enquiry" always prints**, even when cancelled - it's a real
  card-present host call, not a static info screen, and even the card
  prompt's own "CANCEL" fires a physical receipt print. There is no
  side-effect-free way to open this screen; it's opt-in only.
- **"Update parameters" and "Print last receipt" both require a manager
  PIN** we don't have. Cancelling them is safe (confirmed: no print without
  the PIN), but never guess-enter a PIN - repeated wrong attempts could lock
  the account.
- **"Reprint batch" is NOT PIN-gated** - tapping its "Confirm" with the batch
  field left blank reprints the actual last batch. The safe flow only ever
  cancels.
- **The "Transactions" home tile and the Sell-sheet's "Orders" entry may be
  the same destination** - both land on a screen titled "Orders" with
  identical filter tabs and real transaction/order data.
- **Products/Stock/Categories are tabs of one screen**, not three separate
  screens - and the bottom-nav "Run the business" tab lands there directly,
  same destination as Menu → Run the business → Products.
- **Leftover test data was found in two places**: 17 categories and at least
  one customer record named "QA Eswatini Agent - ... CRUD - Created by the
  Stanbic Eswatini QA agent for ...", left over from a prior QA/automation
  pass. Not cleaned up here - flagging it for whoever owns this test store.
- **The Menu screen has a store switcher** (this account has multiple
  stores/MIDs) and a **"Sign out" link directly on it**, not nested under
  Settings as previously assumed.
- **"Grow" is marked "On phone or web"** on the Menu screen - it may not be a
  real in-app destination; the bottom-nav Grow tab locator is unverified.

Locators marked "confirmed live" in the test file were read directly off a
connected device; re-confirm any others against the live widget tree before
trusting them in CI, since UI text/structure can change between app versions
and tenants (this build serves Zambia/Malawi/Eswatini/Botswana from one APK —
confirm the tenant via on-screen branding, not the package name).

## Quick start (one command)

Maestro suite:

```bash
./run_maestro_tests.sh                       # every flow in maestro/flows
./run_maestro_tests.sh maestro/flows/01_device_details_opens.yaml   # a single flow
```

Appium suite:

```bash
./run_tests.sh
```

This creates the venv, installs dependencies, starts an Appium server if one
isn't already running on port 4723 (and stops it afterwards if it started
it), checks the device is visible to `adb`, and runs the suite. Extra
arguments are passed through to pytest, and `DEVICE_UDID` / `APPIUM_PORT` /
`RUN_DESTRUCTIVE` env vars work the same as below, e.g.:

```bash
DEVICE_UDID=1851626263 ./run_tests.sh -k reports
RUN_DESTRUCTIVE=1 ./run_tests.sh -k destructive
```

It still assumes `appium`, `adb`, and Python 3 are already installed — see
Setup below for that one-time install.

## Reports (screenshots of what passed/failed)

Every run writes a self-contained HTML report to `reports/report_<timestamp>.html`
and opens it automatically. Each test row includes a live screenshot of the
device taken right after that test ran — whether it passed, failed, or was
skipped — so you get visual evidence alongside the pass/fail result, not just
a log line. `reports/` is gitignored (generated output, not source).

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

npm install -g appium
appium driver install uiautomator2
```

Requires Android `adb`/SDK on PATH and a device/terminal connected:

```bash
adb devices
```

## Run

Start the Appium server (separate terminal or background):

```bash
appium --port 4723
```

Then, with the device connected:

```bash
DEVICE_UDID=<your-device-udid> pytest tests/test_stanbic_pos_sanity.py -v
```

Environment variables:

| Variable          | Default                               | Meaning                                  |
|-------------------|----------------------------------------|-------------------------------------------|
| `APPIUM_SERVER`   | `http://127.0.0.1:4723`                | Appium server URL                         |
| `DEVICE_UDID`     | `1851626263`                            | ADB device id (`adb devices`)             |
| `APP_PACKAGE`     | `africa.littlefishapp.stanbic.pax.dev`  | App package under test                   |
| `RUN_DESTRUCTIVE` | unset                                   | Set to `1` to enable the real-sale test   |

```bash
RUN_DESTRUCTIVE=1 DEVICE_UDID=<udid> pytest tests/test_stanbic_pos_sanity.py -v -k destructive
```
