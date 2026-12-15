# Pos-Automation-

Appium sanity tests for the Littlefish full-suite POS app (Stanbic flavor),
driving a connected physical PAX terminal.

## Why Appium, not Playwright

This is a native Android (Flutter) app running on a physical PAX terminal, not
a web page — Playwright only drives browsers/Electron, it cannot attach to a
native Android UI. Appium + UiAutomator2 is the equivalent tool here.
Locators use `ACCESSIBILITY_ID`, which matches the app's Flutter
`semanticsIdentifier` (exposed to Android as content-desc).

## What's covered

`tests/test_stanbic_pos_sanity.py` is a navigation/screen-load sanity suite,
not a full functional regression. It confirms every core flow actually opens:

- Home screen + POS action grid (Purchase, Catalog sale, Transactions, Close
  batch, Device details, Update parameters, Print last receipt, Reprint
  batch, Balance enquiry)
- Sell sheet → Catalog sale, Payment Links, Orders, Invoices, Quotations
- Run the business → User Management, Customers
- Reports

One destructive end-to-end cash-sale test is included but skipped by default
(`RUN_DESTRUCTIVE=1` to opt in) — it writes a real transaction and needs a
real product locator filled in first.

Locators marked "confirmed live" in the test file were read directly off a
connected device; re-confirm any others against the live widget tree before
trusting them in CI, since UI text/structure can change between app versions
and tenants (this build serves Zambia/Malawi/Eswatini/Botswana from one APK —
confirm the tenant via on-screen branding, not the package name).

## Quick start (one command)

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
