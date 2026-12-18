#!/usr/bin/env bash
# Single-command entry point: runs the Maestro sanity flows against the
# connected device, then builds an HTML test report (QA results template,
# screenshots embedded) plus a JUnit XML.
#
# Usage:
#   ./run_tests.sh                                          # all numbered flows in maestro/flows
#   ./run_tests.sh maestro/flows/08_customers_screen_opens.yaml   # one or more specific flows
#   DEVICE_UDID=xxxx ./run_tests.sh                         # target a different device
#   RUN_DESTRUCTIVE=1 ./run_tests.sh                        # run maestro/flows_destructive instead
#
# (The old Appium/pytest suite is still in tests/ - run it with pytest directly.)

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export DEVICE_UDID="${DEVICE_UDID:-1851626263}"
export PATH="$PATH:$HOME/.maestro/bin"
export JAVA_HOME="${JAVA_HOME:-$HOME/.sdkman/candidates/java/current}"

if ! command -v adb >/dev/null 2>&1; then
  echo "adb not found on PATH - install Android platform-tools first." >&2
  exit 1
fi

if ! adb devices | grep -q "^${DEVICE_UDID}[[:space:]]"; then
  echo "Device ${DEVICE_UDID} not found via 'adb devices'. Connect it and retry." >&2
  adb devices
  exit 1
fi

if ! command -v maestro >/dev/null 2>&1; then
  echo "maestro not found on PATH - install: brew tap mobile-dev-inc/tap && brew install mobile-dev-inc/tap/maestro" >&2
  exit 1
fi

# Pick what to run. Subflows (go_home, nav_*) are not tests, so default to
# the numbered flows only.
if [ "$#" -gt 0 ]; then
  TARGETS=("$@")
elif [ "${RUN_DESTRUCTIVE:-0}" = "1" ]; then
  TARGETS=(maestro/flows_destructive)
else
  TARGETS=(maestro/flows/[0-9]*.yaml)
fi

# A stale Maestro driver on the device (e.g. after an aborted run or another
# uiautomator client) makes the next run die with "Device server died".
adb -s "$DEVICE_UDID" shell am force-stop dev.mobile.maestro >/dev/null 2>&1 || true
adb -s "$DEVICE_UDID" shell am force-stop dev.mobile.maestro.test >/dev/null 2>&1 || true

mkdir -p reports
STAMP="$(date +%Y%m%d-%H%M%S)"
JUNIT_FILE="reports/maestro_report_${STAMP}.xml"
HTML_FILE="reports/maestro_report_${STAMP}.html"
DEBUG_DIR="reports/maestro_debug_${STAMP}"

echo "Running ${#TARGETS[@]} Maestro target(s) against device ${DEVICE_UDID}..."
maestro --device "$DEVICE_UDID" test "${TARGETS[@]}" --format junit --output "$JUNIT_FILE" --debug-output "$DEBUG_DIR"
TEST_EXIT=$?

echo ""
if [ -f "$JUNIT_FILE" ]; then
  python3 -I make_report.py --junit "$JUNIT_FILE" --debug "$DEBUG_DIR" --out "$HTML_FILE" \
    || echo "Could not build the HTML report (JUnit still available)." >&2
fi
echo "HTML report: ${SCRIPT_DIR}/${HTML_FILE}"
echo "JUnit report: ${SCRIPT_DIR}/${JUNIT_FILE}"
echo "Per-step logs and screenshots: ${SCRIPT_DIR}/${DEBUG_DIR}"
if [ -t 1 ] && [ -f "$HTML_FILE" ] && command -v open >/dev/null 2>&1; then
  open "$HTML_FILE" 2>/dev/null || true
fi

exit "$TEST_EXIT"
