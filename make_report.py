#!/usr/bin/env python3
"""Build the QA test-results HTML report (QA_Test_Results_Template design) from a
Maestro run: a JUnit XML file plus the run's debug-output folder (screenshots).

Usage (run_tests.sh calls this for you):
    python3 -I make_report.py --junit reports/x.xml --debug reports/x_debug --out reports/x.html

Everything shown is derived from the run itself; nothing is invented. Sections
that need data we do not have (Jira roll-ups, test data created) are left out.
"""
import argparse, base64, datetime, glob, html, os, re, shutil, subprocess, sys
import xml.etree.ElementTree as ET

CSS = """
:root{
  --bg:#00110f; --card:#012a2d; --card-line:#0b4a4c; --head:#023a3d;
  --text:#e6f1ef; --muted:#9db8b4; --pass:#8fe3c5; --fail:#ff6b3d; --warn:#ffb020;
  --link:#a9a8ff; --accent:#5fd6c0;
}
*{box-sizing:border-box}
html{background:#111}
body{margin:0 auto;max-width:1040px;padding:24px;background:var(--bg);color:var(--text);
  font:15px/1.55 Inter,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}
h1{font-size:44px;line-height:1.1;margin:8px 0 14px;letter-spacing:-.02em}
h2{font-size:26px;margin:48px 0 6px}
h3{font-size:15px;margin:0 0 6px}
a{color:var(--link)}
.eyebrow{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);font-weight:600}
.subtitle{color:var(--pass);font-size:20px;margin:0 0 14px}
.lede{max-width:780px;font-size:17px}
.sub{color:var(--muted);font-size:13px;margin:0 0 14px}
.meta{display:flex;flex-wrap:wrap;gap:6px 26px;font-size:13px;color:var(--muted);margin-top:16px}
.meta b{color:#fff;margin-right:4px}
.chip{display:inline-block;font-size:12px;padding:1px 10px;border:1px solid var(--card-line);border-radius:99px;color:var(--pass);background:rgba(95,214,192,.08);white-space:nowrap}
.tag{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:2px 9px;border-radius:4px;border:1px solid}
.tag.high{color:var(--fail);border-color:var(--fail)}
.tag.medium{color:var(--warn);border-color:var(--warn)}
.tag.low{color:var(--muted);border-color:var(--muted)}
.grid{display:grid;gap:14px;grid-template-columns:repeat(3,1fr)}
.card{background:var(--card);border:1px solid var(--card-line);border-radius:14px;padding:18px 20px;break-inside:avoid}
.card h3{color:#fff}
.card p{margin:0;color:#cfe3df}
.big{font-size:44px;font-weight:700;line-height:1}
.big.pass{color:var(--pass)} .big.fail{color:var(--fail)}
.big + div{color:var(--muted);font-size:13px;margin-top:6px}
.row{display:flex;justify-content:space-between;align-items:baseline;gap:10px}
.row small{color:var(--muted);font-size:12px;text-align:right}
.bar{height:10px;border-radius:99px;margin:12px 0 8px;background:linear-gradient(90deg,var(--pass) calc(var(--pass)*1%),var(--fail) 0)}
.nums{font-size:14px}
.nums .p{color:var(--pass);font-weight:700} .nums .f{color:var(--fail);font-weight:700}
.nums small{color:var(--muted)}
.legend{font-size:13px;color:var(--muted);margin:12px 0 0}
.tablewrap{border:1px solid var(--card-line);border-radius:14px;overflow:hidden}
table{width:100%;border-collapse:collapse;font-size:14px;background:var(--card)}
thead th{background:var(--head);text-align:left;font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);padding:12px 10px}
tbody td{padding:12px 10px;border-top:1px solid var(--card-line);vertical-align:top}
tbody tr{break-inside:avoid}
td.id{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;white-space:nowrap}
td small{display:block;color:var(--muted);font-size:12px;margin-top:4px}
td.none,.dash{color:var(--muted)}
.res{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:2px 8px;border-radius:4px;border:1px solid}
.res.pass{color:var(--pass);border-color:#2b7a68;background:rgba(143,227,197,.1)}
.res.fail{color:var(--fail);border-color:var(--fail);background:rgba(255,107,61,.1)}
.res.notrun,.res.na,.res.only{color:var(--muted);border-color:var(--card-line);background:rgba(255,255,255,.03)}
.groupbar{display:flex;align-items:center;gap:10px;margin:28px 0 12px;color:var(--muted);font-size:13px}
.case{margin-bottom:14px}
.case .head{display:flex;justify-content:space-between;gap:12px;align-items:center}
.case .title{font-weight:700;color:#fff}
.case .area{color:var(--muted);font-size:13px;margin:6px 0 10px}
.mono{font-family:ui-monospace,Menlo,Consolas,monospace}
.label{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:14px 0 8px}
.shots{display:flex;flex-wrap:wrap;gap:12px}
.shot{width:240px}
.shot .img{height:260px;border-radius:8px;background:#dfe9e7;display:flex;align-items:center;justify-content:center;color:#6b8a85;font-size:12px;text-align:center;padding:10px}
.shot.wide{width:500px} .shot.wide .img{height:260px}
.shot img{display:block;width:100%;border-radius:8px}
.shot code{display:block;font-size:11px;color:var(--muted);margin-top:4px}
.issue .num{color:var(--muted);font-weight:700}
.issue .tags{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
.issue h3{font-size:17px}
.issue p{margin:6px 0}
.issue p b{color:#fff;margin-right:6px}
.ticket{border-left:3px solid var(--card-line);padding:6px 0 6px 12px;margin:12px 0;font-size:14px}
.ticket .st{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;padding:3px 10px;border-radius:4px;background:#023a3d;color:var(--muted);margin-right:8px}
footer{margin-top:36px;padding-top:16px;border-top:1px solid var(--card-line);color:var(--muted);font-size:13px}
@media (max-width:760px){.grid{grid-template-columns:1fr}h1{font-size:32px}}
@media print{
  html{background:var(--bg)} body{padding:0}
  .card,.case,.issue{break-inside:avoid}
}
"""

# Area per flow, by keyword in the flow name (first match wins).
AREAS = [
    ("home", "Home"), ("device_details", "Device"), ("update_parameters", "Device"),
    ("purchase", "Payments"), ("close_batch", "Payments"), ("reprint", "Payments"),
    ("print_last", "Payments"), ("transactions", "Payments"), ("balance", "Payments"),
    ("catalog_sale", "Sell"), ("sell", "Sell"), ("payment_links", "Sell"),
    ("quotations", "Sell"), ("invoices", "Sell"), ("orders", "Sell"),
    ("customers", "Run the business"), ("customer_form", "Run the business"),
    ("user_management", "Run the business"), ("products", "Run the business"),
    ("categories", "Run the business"), ("stock", "Run the business"),
    ("run_the_business", "Run the business"), ("grow", "Grow"),
    ("reports", "Reports"), ("settings", "Settings"), ("menu", "Menu"),
]


def esc(s):
    return html.escape(str(s), quote=True)


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def adb(udid, *args):
    return run(["adb", "-s", udid, "shell", *args]) if udid else ""


def area_of(name):
    low = name.lower()
    for key, area in AREAS:
        if key in low:
            return area
    return "Other"


def title_of(name):
    t = re.sub(r"^\d+_", "", name).replace("_", " ").strip()
    return t[:1].upper() + t[1:]


def flow_id(name):
    m = re.match(r"(\d+)_", name)
    return "FL-" + m.group(1) if m else "FL-" + re.sub(r"\W+", "-", name)[:12]


def pct(p, f):
    return round(p * 100 / (p + f)) if (p + f) else 0


def embed(path):
    """Return (data-uri, size-note). Downscale/convert with sips when available."""
    src = path
    tmp = None
    if shutil.which("sips"):
        tmp = path + ".tmp.jpg"
        r = subprocess.run(["sips", "-Z", "900", "-s", "format", "jpeg", "-s", "formatOptions", "80",
                            path, "--out", tmp], capture_output=True)
        if r.returncode == 0 and os.path.exists(tmp):
            src = tmp
    mime = "image/jpeg" if src.endswith(".jpg") else "image/png"
    with open(src, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    if tmp and os.path.exists(tmp):
        os.remove(tmp)
    return "data:%s;base64,%s" % (mime, data)


def shots_for(debug, name):
    """Screenshots Maestro saved for this flow: step screenshots + takeScreenshot output."""
    found = []
    for root in (debug,):
        for p in glob.glob(os.path.join(root, "**", name, "**", "*.png"), recursive=True):
            found.append(p)
        for p in glob.glob(os.path.join(root, "**", name + "*.png"), recursive=True):
            found.append(p)
    # order: by step number in the file name when present, else by mtime
    def key(p):
        m = re.search(r"step-(\d+)", os.path.basename(p))
        return (int(m.group(1)) if m else 10**6, os.path.getmtime(p))
    return sorted(set(found), key=key)


def parse(junit):
    root = ET.parse(junit).getroot()
    out = []
    for tc in root.iter("testcase"):
        fail = tc.find("failure")
        err = tc.find("error")
        node = fail if fail is not None else err
        status = (tc.get("status") or "").upper()
        passed = node is None and status in ("SUCCESS", "")
        out.append(dict(name=tc.get("name"), passed=passed, time=float(tc.get("time") or 0),
                        msg=((node.text or node.get("message") or "").strip() if node is not None else ""),
                        skipped=status == "SKIPPED"))
    suite = next(root.iter("testsuite"), None)
    return out, (suite.get("device") if suite is not None else None), (suite.get("timestamp") if suite is not None else None)


def build(junit, debug, outpath, args):
    flows, udid, ts = parse(junit)
    flows = [f for f in flows if not f["skipped"]]
    udid = args.device or udid or ""
    when = datetime.datetime.fromisoformat(ts) if ts else datetime.datetime.now()
    date = when.strftime("%d %b %Y")

    model = adb(udid, "getprop", "ro.product.model")
    android = adb(udid, "getprop", "ro.build.version.release")
    pkg = args.package
    ver = ""
    if udid:
        m = re.search(r"versionName=(\S+)", adb(udid, "dumpsys", "package", pkg))
        ver = m.group(1) if m else ""
    device = " · ".join(x for x in (model, ("Android " + android) if android else "") if x)
    tester = args.tester or run(["git", "config", "user.name"]) or "QA"

    for f in flows:
        f["id"] = flow_id(f["name"])
        f["area"] = area_of(f["name"])
        f["title"] = title_of(f["name"])
        f["shots"] = shots_for(debug, f["name"]) if debug else []

    total = len(flows)
    npass = sum(f["passed"] for f in flows)
    nfail = total - npass
    platform = args.platform
    plat_sub = " · ".join(x for x in ("v" + ver if ver else "", device, date) if x)

    h = []
    A = h.append
    A('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
      '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
      '<title>%s test results</title>\n<style>%s</style>\n</head>\n<body>\n' % (esc(args.client + " " + args.product), CSS))

    # 1. header
    works = ""
    areas = {}
    for f in flows:
        a = areas.setdefault(f["area"], [0, 0])
        a[0 if f["passed"] else 1] += 1
    full = sorted(k for k, (p, fl) in areas.items() if fl == 0)
    if full:
        works = " Fully passing areas: %s." % ", ".join(full)
    failed_names = ", ".join(f["title"] for f in flows if not f["passed"])
    lede = "We ran %d checks on %s: %d passed and %d failed.%s" % (total, platform, npass, nfail, works)
    if nfail:
        lede += " Failed: %s." % failed_names
    A('<header>\n  <div class="eyebrow">%s QA · %s <span class="chip">%s</span></div>\n'
      '  <h1>%s %s test results</h1>\n  <p class="subtitle">%s</p>\n  <p class="lede">%s</p>\n'
      '  <div class="meta"><span><b>Client</b>%s</span><span><b>Pack</b>%s</span>'
      '<span><b>%s</b>%s</span></div>\n</header>\n' % (
          esc(args.company), esc(args.environment), esc(tester), esc(args.client), esc(args.product),
          esc(platform), esc(lede), esc(args.client), esc(args.pack), esc(platform), esc(plat_sub)))

    # 2. at a glance
    A('<h2>At a glance</h2>\n<div class="grid">\n'
      '  <div class="card"><div class="big">%d</div><div>checks run</div></div>\n'
      '  <div class="card"><div class="big pass">%d</div><div>passed</div></div>\n'
      '  <div class="card"><div class="big fail">%d</div><div>failed</div></div>\n</div>\n' % (total, npass, nfail))
    A('<div class="grid" style="margin-top:14px">\n  <div class="card">\n'
      '    <div class="row"><h3>%s</h3><small>%s</small></div>\n'
      '    <div class="bar" style="--pass:%d"></div>\n'
      '    <div class="nums"><span class="p">%d</span> <small>pass</small> &nbsp; <span class="f">%d</span> <small>fail</small></div>\n'
      '    <small style="color:var(--muted)">%d checks run</small>\n  </div>\n</div>\n' % (
          esc(platform), esc(plat_sub), pct(npass, nfail), npass, nfail, total))

    # 3. by area
    A('<h2>What is working, by area</h2>\n<p class="sub">Passes and fails across all checks in this run.</p>\n<div class="grid">\n')
    for area, (p, fl) in sorted(areas.items(), key=lambda kv: (-pct(*kv[1]), kv[0])):
        A('  <div class="card">\n    <div class="row"><h3>%s</h3><small>%d checks</small></div>\n'
          '    <div class="bar" style="--pass:%d"></div>\n'
          '    <div class="nums"><span class="p">%d</span> pass · <span class="f">%d</span> fail</div>\n  </div>\n' % (
              esc(area), p + fl, pct(p, fl), p, fl))
    A('</div>\n')

    # 4. how tested
    nshots = sum(len(f["shots"]) for f in flows)
    A('<h2>How this was tested</h2>\n<div class="grid">\n'
      '  <div class="card"><h3>Automated Maestro flows</h3><p>%d flows were run one after another on the %s, '
      'driving the installed app through its screens the way a person would.</p></div>\n'
      '  <div class="card"><h3>Evidence for every result</h3><p>%d screenshots were captured during the run. '
      'Checks with no screenshot say so in the table.</p></div>\n'
      '  <div class="card"><h3>Nothing guessed</h3><p>A check passes only when every step and assertion in its flow '
      'passed. A failure shows the exact message from Maestro.</p></div>\n</div>\n' % (total, esc(device or platform), nshots))

    # 5. all checks table
    A('<h2>All checks</h2>\n<p class="sub">One row per flow. IDs are the flow numbers (FL-08 is flow 08).</p>\n'
      '<p class="sub">Showing %d of %d checks</p>\n<div class="tablewrap">\n<table>\n  <thead>\n'
      '    <tr><th>ID</th><th>Area</th><th>Check</th><th>%s</th><th>Evidence</th></tr>\n  </thead>\n  <tbody>\n' % (total, total, esc(platform)))
    fails = [f for f in flows if not f["passed"]]
    for f in flows:
        if f["passed"]:
            res = '<span class="res pass">Pass</span>'
        else:
            res = '<span class="res fail">Fail</span>'
        if f["shots"]:
            n = len(f["shots"])
            ev = '<a href="#ev-%s">%d screenshot%s ↓</a>' % (f["id"], n, "" if n == 1 else "s")
        elif not f["passed"]:
            ev = '<a href="#issue-%02d">details ↓</a>' % (fails.index(f) + 1)
        else:
            ev = None
        A('    <tr>\n      <td class="id">%s</td><td>%s</td>\n      <td>%s</td>\n      <td>%s</td>\n      %s\n    </tr>\n' % (
            esc(f["id"]), esc(f["area"]), esc(f["title"]), res,
            ('<td>%s</td>' % ev) if ev else '<td class="none">none</td>'))
    A('  </tbody>\n</table>\n</div>\n')

    # 6. evidence
    A('<h2>Evidence by check</h2>\n<p class="sub">Grouped Fail then Pass. Screenshots keep their true proportions.</p>\n')
    for label, cls, group in (("Fail", "fail", [f for f in flows if not f["passed"] and f["shots"]]),
                              ("Pass", "pass", [f for f in flows if f["passed"] and f["shots"]])):
        if not group:
            continue
        A('<div class="groupbar"><span class="res %s">%s</span> %d checks</div>\n' % (cls, label, len(group)))
        for f in group:
            obs = ("Every step of the flow ran and its assertions held." if f["passed"]
                   else "Failed: " + f["msg"].replace("\n", " "))
            A('<div class="card case" id="ev-%s">\n  <div class="head">\n    <div><span class="mono">%s</span> &nbsp;<span class="title">%s</span></div>\n'
              '    <div><small style="color:var(--muted)">%s</small> <span class="res %s">%s</span></div>\n  </div>\n'
              '  <div class="area">%s</div>\n  <p>%s</p>\n  <div class="label">%s</div>\n  <div class="shots">\n' % (
                  esc(f["id"]), esc(f["id"]), esc(f["title"]), esc(platform), cls, label, esc(f["area"]), esc(obs), esc(platform)))
            for s in f["shots"][-4:]:
                A('    <div class="shot"><img src="%s" alt="%s"><code>%s</code></div>\n' % (
                    embed(s), esc(os.path.basename(s)), esc(os.path.basename(s))))
            A('  </div>\n</div>\n')

    # 7. failed checks
    if fails:
        A('<h2>Failed checks</h2>\n<p class="sub">%d checks failed in this run. No Jira tickets are linked, because none were supplied.</p>\n' % len(fails))
        for i, f in enumerate(fails, 1):
            A('<div class="card issue" id="issue-%02d">\n  <div class="tags"><span class="num">#%02d</span><span class="chip">%s</span><span class="chip">%s</span></div>\n'
              '  <h3>%s</h3>\n  <p><b>What happened</b>%s</p>\n  <p class="sub">Check %s (%s).</p>\n</div>\n' % (
                  i, i, esc(platform), esc(f["area"]), esc(f["title"]), esc(f["msg"].replace("\n", " ") or "Flow failed."),
                  esc(f["id"]), esc(f["name"] + ".yaml")))

    A('<footer>\n  Passwords are not recorded anywhere in this run. Prepared by %s, %s QA. Generated from the Maestro run of %s.\n</footer>\n</body>\n</html>\n' % (
        esc(tester), esc(args.company), esc(date)))

    with open(outpath, "w", encoding="utf-8") as fh:
        fh.write("".join(h))
    return total, npass, nfail


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--junit", required=True)
    ap.add_argument("--debug", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default=os.environ.get("DEVICE_UDID", ""))
    ap.add_argument("--package", default="africa.littlefishapp.stanbic.pax.dev")
    ap.add_argument("--client", default=os.environ.get("REPORT_CLIENT", "Stanbic Bank"))
    ap.add_argument("--product", default=os.environ.get("REPORT_PRODUCT", "POS app"))
    ap.add_argument("--platform", default=os.environ.get("REPORT_PLATFORM", "Android POS terminal"))
    ap.add_argument("--pack", default=os.environ.get("REPORT_PACK", "Maestro sanity flows"))
    ap.add_argument("--company", default=os.environ.get("REPORT_COMPANY", "Littlefish"))
    ap.add_argument("--environment", default=os.environ.get("REPORT_ENV", "DEV environment"))
    ap.add_argument("--tester", default=os.environ.get("REPORT_TESTER", ""))
    a = ap.parse_args()
    t, p, f = build(a.junit, a.debug, a.out, a)
    print("Report: %s (%d checks, %d passed, %d failed)" % (a.out, t, p, f))
