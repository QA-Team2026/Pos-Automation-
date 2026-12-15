"""
Attaches a screenshot of the connected device to every test's row in the
pytest-html report - whether it passed or failed - so the report doubles
as visual evidence of what was actually on screen at the end of each check.
"""

import pytest

try:
    from pytest_html import extras
except ImportError:
    extras = None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    report.extras = getattr(report, "extras", [])

    # Only after the test body itself has run (not setup/teardown), and
    # only when pytest-html is installed (it is optional at the pytest
    # level even though it's in requirements.txt, so degrade gracefully).
    if report.when != "call" or extras is None:
        return

    driver = item.funcargs.get("driver")
    if driver is None:
        return

    try:
        screenshot_b64 = driver.get_screenshot_as_base64()
    except Exception:
        screenshot_b64 = None

    if screenshot_b64:
        report.extras.append(extras.image(screenshot_b64, mime_type="image/png"))
        report.extras.append(extras.html(f"<p>{report.outcome.upper()}: {item.name}</p>"))
