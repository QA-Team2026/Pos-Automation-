#!/usr/bin/env bash
# Single-command entry point for the Maestro suite - same job as run_tests.sh
# but for maestro/flows instead of the Appium pytest suite.
#
# Usage:
#   ./run_maestro_tests.sh                       # run every flow in maestro/flows
#   ./run_maestro_tests.sh maestro/flows/01_device_details_opens.yaml
#   DEVICE_UDID=xxxx ./run_maestro_tests.sh

set -euo pipefail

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
  echo "maestro not found on PATH - run: curl -Ls \"https://get.maestro.mobile.dev\" | bash" >&2
  exit 1
fi

mkdir -p reports
REPORT_FILE="reports/maestro_report_$(date +%Y%m%d-%H%M%S).xml"

TARGET="${1:-maestro/flows}"

echo "Running Maestro flow(s) '${TARGET}' against device ${DEVICE_UDID}..."
maestro --device "$DEVICE_UDID" test "$TARGET" --format junit --output "$REPORT_FILE"
TEST_EXIT=$?

echo ""
echo "JUnit report: ${SCRIPT_DIR}/${REPORT_FILE}"

exit "$TEST_EXIT"
