#!/usr/bin/env bash
# Single-command entry point: sets up the venv, starts Appium if needed,
# runs the sanity suite against the connected device, then cleans up.
#
# Usage:
#   ./run_tests.sh                      # run the default sanity suite
#   ./run_tests.sh -k reports            # pass extra pytest args through
#   DEVICE_UDID=xxxx ./run_tests.sh      # target a different device
#   RUN_DESTRUCTIVE=1 ./run_tests.sh -k destructive

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APPIUM_PORT="${APPIUM_PORT:-4723}"
export DEVICE_UDID="${DEVICE_UDID:-1851626263}"
export APPIUM_SERVER="${APPIUM_SERVER:-http://127.0.0.1:${APPIUM_PORT}}"

STARTED_APPIUM=0
APPIUM_PID=""

cleanup() {
  if [ "$STARTED_APPIUM" = "1" ] && [ -n "$APPIUM_PID" ]; then
    echo "Stopping the Appium server this script started (pid $APPIUM_PID)..."
    kill "$APPIUM_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

if ! command -v adb >/dev/null 2>&1; then
  echo "adb not found on PATH - install Android platform-tools first." >&2
  exit 1
fi

if ! adb devices | grep -q "^${DEVICE_UDID}[[:space:]]"; then
  echo "Device ${DEVICE_UDID} not found via 'adb devices'. Connect it and retry." >&2
  adb devices
  exit 1
fi

if ! command -v appium >/dev/null 2>&1; then
  echo "appium not found on PATH - run: npm install -g appium && appium driver install uiautomator2" >&2
  exit 1
fi

if lsof -nP -iTCP:"$APPIUM_PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Appium server already running on port ${APPIUM_PORT} - reusing it."
else
  echo "Starting Appium server on port ${APPIUM_PORT}..."
  nohup appium --port "$APPIUM_PORT" > appium.log 2>&1 &
  APPIUM_PID=$!
  STARTED_APPIUM=1
  for _ in $(seq 1 30); do
    if grep -q "Appium REST http interface listener started" appium.log 2>/dev/null; then
      break
    fi
    sleep 1
  done
  if ! lsof -nP -iTCP:"$APPIUM_PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Appium server did not come up - check appium.log" >&2
    exit 1
  fi
fi

if [ ! -d venv ]; then
  echo "Creating virtualenv..."
  python3 -m venv venv
fi
# shellcheck disable=SC1091
source venv/bin/activate
pip install -q -r requirements.txt

mkdir -p reports
REPORT_FILE="reports/report_$(date +%Y%m%d-%H%M%S).html"

echo "Running tests against device ${DEVICE_UDID}..."
set +e
pytest tests/test_stanbic_pos_sanity.py -v \
  --html="$REPORT_FILE" --self-contained-html \
  "$@"
TEST_EXIT=$?
set -e

echo ""
echo "HTML report (screenshots embedded for every pass/fail): ${SCRIPT_DIR}/${REPORT_FILE}"
if [ -t 1 ] && command -v open >/dev/null 2>&1; then
  open "$REPORT_FILE" 2>/dev/null || true
fi

exit "$TEST_EXIT"
