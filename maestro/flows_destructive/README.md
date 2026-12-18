# Opt-in flows: real side effects

These flows are **not** run by `./run_maestro_tests.sh` (which only targets
`maestro/flows/`, not this directory) and are not safe defaults - each one
causes a real, hard-to-undo side effect on the connected device, the
merchant's catalog/transaction data, or physical hardware (receipt printer).

Run one explicitly and deliberately, e.g.:

```bash
maestro --device 1851626263 test maestro/flows_destructive/balance_enquiry.yaml
```

Same philosophy as `RUN_DESTRUCTIVE=1` in `tests/test_stanbic_pos_sanity.py` -
these are the Maestro equivalent of that gate, just split into files instead
of an env var, since Maestro has no native "skip unless flagged" primitive.

| Flow | Why it's here, not in flows/ |
|---|---|
| `balance_enquiry.yaml` | CONFIRMED LIVE: this is a real card-present host call (opens a "Tap, Insert or Swipe Card" prompt), and even tapping its own "CANCEL" fires a real physical receipt print. There is no side-effect-free way to open this screen at all. |
| `close_batch_confirm.yaml` | Completing a batch close is a real end-of-day settlement action against the terminal/acquirer - not reversible by re-running the test. `flows/11_close_batch_opens.yaml` already covers the confirmed-safe navigate-and-cancel path. |
| `logout.yaml` | Logs the current session out for real - breaks every other flow's "reuse existing session" assumption for any test run after it in the same suite, and needs the password to log back in (not stored in this repo). CONFIRMED LIVE: "Sign out" is directly on the Menu screen, not nested under Settings. |
| `catalog_sale_cash_end_to_end.yaml` | Completes a real cash sale - writes a real transaction + stock decrement, same caveat as `test_destructive_catalog_sale_cash_end_to_end` in the Appium suite. Needs a real product tile locator filled in before use (see TODO in the file). `flows/25_catalog_sale_keypad_library_tabs.yaml` already covers the confirmed-safe Keypad/Library tab exploration without tapping a product. |

`print_last_receipt` and `reprint_batch` used to be stubs here too, but
exploratory testing found both are actually safe to open-and-cancel (PIN-gated
or explicit-cancel respectively, confirmed no print happens on cancel) - see
`flows/23_print_last_receipt_opens.yaml` and `flows/24_reprint_batch_opens.yaml`.

Only `balance_enquiry.yaml` has been run this session (to confirm the finding
above); the rest are documented stubs/real-action flows, not yet run.
