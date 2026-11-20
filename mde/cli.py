"""Command line: `demo` writes the fictional Woodgrove Securities data to sample_data/ and builds the outputs; `review` runs
on your own files."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report, simulate
from .checks import money, pl, review, summary
from .model import load

OUTPUTS = ("report.html", "entitlement-pack.md", "entitlements.csv", "switch-off.csv", "packages.csv", "invoice.csv", "desks.csv",
           "applications.csv", "findings.csv", "actions.csv")


def run(data: Path, out: Path, title: str | None = None) -> dict:
    d = load(data)
    rv = review(d)
    title = title or f"{d.settings.organisation} · market data entitlement review"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(report.render_html(d, rv, title), encoding="utf-8")
    (out / "entitlement-pack.md").write_text(report.pack_md(d, rv, title), encoding="utf-8")
    report.write_csv(out / "entitlements.csv", rv.entitlements, ["platform", "user", "name", "desk", "package", "granted", "approved_by", "last_used",
                                                                 "monthly_fee", "verdict", "findings"])
    report.write_csv(out / "switch-off.csv", rv.switch_off, ["platform", "user", "name", "package", "reason", "monthly_saving", "by"])
    report.write_csv(out / "packages.csv", rv.packages, ["platform", "package", "content", "level", "basis", "fee", "entitled", "used", "apps",
                                                         "monthly_cost", "non_display_licence"])
    report.write_csv(out / "invoice.csv", rv.invoice, ["platform", "package", "billed", "declared", "entitled", "difference", "amount"])
    report.write_csv(out / "desks.csv", rv.desks, ["desk", "users", "entitlements", "monthly_cost", "to_switch_off", "monthly_saving", "score"])
    report.write_csv(out / "applications.csv", rv.apps, ["app", "name", "platform", "packages", "owner", "last_used", "state"])
    report.write_findings(rv, out / "findings.csv")
    report.write_actions(rv, out / "actions.csv")
    sm = summary(d, rv)
    sm["currency"] = d.settings.currency
    return sm


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="mde", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    dm = sub.add_parser("demo", help="write the fictional data to sample_data/ and build the outputs")
    dm.add_argument("--data", type=Path, default=Path("sample_data"))
    dm.add_argument("--out", type=Path, default=Path("output"))
    rv = sub.add_parser("review", help="build the outputs from your own files")
    rv.add_argument("data", type=Path, help="folder with entitlements.csv and the optional exports")
    rv.add_argument("--out", type=Path, default=Path("output"))
    rv.add_argument("--title", help="title of the report and the pack")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            simulate.write(a.data)
            sm = run(a.data, a.out)
        else:
            sm = run(a.data, a.out, a.title)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    c = sm["currency"]
    print(f"{sm['status']}: {sm['score']} % clean across {sm['entitlements']} entitlements of {sm['users']} people, {money(sm['cost'], c)} a month; "
          f"{sm['switch_off']} to switch off saving {money(sm['saving'], c)} a month, {sm['leavers']} leavers or unknown accounts still entitled, "
          f"{pl(sm['idle_packages'], 'idle package')}, {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}")
    print(f"outputs in {a.out}/: {', '.join(OUTPUTS)}")
    return 0
