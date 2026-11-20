"""Outputs: report.html (score and tiles, decisions, the switch-off list, every finding by area, packages with their cost and
real use, the invoice against entitlements and declarations, the non-display applications and the desks), entitlement-pack.md
(the page for the market data manager and the desk heads) and the CSVs: entitlements, switch-off, packages, invoice, desks,
applications, findings and actions."""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .checks import AREAS, Review, money, pl, summary
from .model import FILES, Data

e = html.escape


def write_csv(path: Path, rows: list[dict], header: list[str] | None = None) -> None:
    header = header or (list(rows[0].keys()) if rows else ["none"])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows([{k: ("" if r.get(k) is None else r.get(k)) for k in header} for r in rows])


def write_findings(rv: Review, path: Path) -> None:
    write_csv(path, [{"severity": f.severity, "area": AREAS[f.area], "code": f.code, "subject": f.subject, "finding": f.text,
                      "items": " ".join(f.items), "monthly_saving": round(f.saving, 2), "owner": f.owner,
                      "due": f.due.isoformat() if f.due else "", "action": f.action} for f in rv.findings],
              ["severity", "area", "code", "subject", "finding", "items", "monthly_saving", "owner", "due", "action"])


def write_actions(rv: Review, path: Path) -> None:
    rows = [{"ref": f"A{n:03d}", "severity": f.severity, "action": f.action, "subject": f.subject, "owner": f.owner,
             "due": f.due.isoformat() if f.due else "", "done": ""} for n, f in enumerate(rv.findings, 1)]
    write_csv(path, rows, ["ref", "severity", "action", "subject", "owner", "due", "done"])


def _day(x) -> str:
    return "" if not x else f"{x:%d %b %Y}"


def _trend(d: Data, rv: Review) -> str:
    p = d.settings.previous_score
    if p is None:
        return ""
    diff = round(rv.score - p, 1)
    return f"{'+' if diff >= 0 else ''}{diff} points on the last review ({p} %)"


def pack_md(d: Data, rv: Review, title: str) -> str:
    s, sm, cur = d.settings, summary(d, rv), d.settings.currency
    out = [f"# {title}", "", f"Review of {_day(s.review_date)} · {sm['entitlements']} entitlements of {sm['users']} people on {sm['packages']} packages"
           + (f" · invoice cut-off {_day(s.invoice_cutoff)}" if s.invoice_cutoff else ""), "",
           f"**Result: {rv.status}** · clean entitlements **{rv.score} %**" + (f" · {_trend(d, rv)}" if _trend(d, rv) else ""), "",
           "## Headlines", "",
           f"- Market data costs {money(rv.cost, cur)} a month; switching off {sm['switch_off']} entitlements saves {money(rv.saving, cur)} a month "
           f"({money(rv.saving * 12, cur)} a year).",
           f"- Still entitled after leaving or with no account in the directory: {pl(sm['leavers'], 'person', 'people')}.",
           f"- {pl(sm['idle_packages'], 'package')} nobody uses.",
           f"- {sm['red']} red and {sm['amber']} amber findings, {sm['decisions']} decisions.", "", "## Decisions", ""]
    out += [f"{n}. **{x['decision']}** — {x['detail']} · {x['owner']} · by {_day(x['due'])}" for n, x in enumerate(rv.decisions, 1)] or ["None this time."]
    out += ["", "## Red findings", ""]
    out += [f"- **{f.code}** {f.text} → {f.action} ({f.owner}, {_day(f.due)})" for f in rv.findings if f.severity == "RED"] or ["None."]
    out += ["", "## Switch off before the cut-off", "", "| Person | Platform | Package | Why | Saving a month |", "|---|---|---|---|---:|"]
    out += [f"| {r['name'] or r['user']} | {r['platform']} | {r['package']} | {r['reason']} | {money(r['monthly_saving'], cur)} |" for r in rv.switch_off]
    out += ["", "## Desks", "", "| Desk | People | Entitlements | Cost a month | To switch off | Clean |", "|---|---:|---:|---:|---:|---:|"]
    out += [f"| {g['desk']} | {g['users']} | {g['entitlements']} | {money(g['monthly_cost'], cur)} | {g['to_switch_off']} | {g['score']} % |" for g in rv.desks]
    out += ["", "## Sources", ""] + [f"- {FILES[k]} ({k}): {v} rows" for k, v in d.sources.items()]
    out += ["", "## Notes", "", "- Fees are this organisation's own contract figures (packages.csv); unused and grace periods are its policy (settings.json).",
            "- Amber findings and actions: findings.csv and actions.csv; every entitlement with its verdict: entitlements.csv.", ""]
    return "\n".join(out)


CSS = """
:root{--bg:#f2eee6;--card:#fbf8f3;--ink:#0e1a24;--muted:#5d6670;--line:#e2dccf;--ok:#1e7a4c;--warn:#a46200;--bad:#b42318;--track:#e8e2d6}
@media (prefers-color-scheme:dark){:root{--bg:#0e1a24;--card:#142331;--ink:#f2eee6;--muted:#a9b3bb;--line:#24364a;--ok:#4cc38a;
--warn:#f0a83a;--bad:#f2685c;--track:#2b333b}}
*{box-sizing:border-box}body{border-top:4px solid #c4672b}h1{font-weight:800;letter-spacing:-.025em;text-transform:uppercase;line-height:1.05}h1::before{content:"IGG · IT Ops toolkit";display:block;font:600 11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:#c4672b;margin-bottom:10px}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:28px 18px 60px}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 12px}
.muted{color:var(--muted)}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}.tile b{display:block;font-size:24px}
.overall{display:inline-block;margin-top:14px;padding:6px 14px;border-radius:99px;font-weight:700;border:2px solid currentColor}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}tr:last-child td{border-bottom:0}.wrap{overflow-x:auto}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.pill{display:inline-block;white-space:nowrap;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600;border:1px solid currentColor}
.red{color:var(--bad)}.amber{color:var(--warn)}.green{color:var(--ok)}td.fix{font-size:13px;color:var(--muted);min-width:200px;max-width:340px}
.bar{display:inline-block;width:90px;height:8px;border-radius:4px;background:var(--track);vertical-align:middle;margin-right:8px;overflow:hidden}
.bar i{display:block;height:100%}.brk{overflow-wrap:anywhere;word-break:break-word}footer{margin-top:40px;font-size:13px}
"""

def _pill(x: str) -> str:
    return f"<span class='pill {x.lower()}'>{e(x)}</span>"


def _table(head: list[str], rows: list[str], empty: str = "Nothing to show.") -> str:
    if not rows:
        rows = [f"<tr><td colspan='{len(head)}'>{e(empty)}</td></tr>"]
    return "<div class='wrap'><table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join(rows) + "</table></div>"


def _g(x) -> str:
    return "" if x is None else f"{x:g}"


def _bar(score: float, s) -> str:
    cls = "ok" if score >= s.score_amber else "warn" if score >= s.score_red else "bad"
    return f"<span class='bar'><i style='width:{max(0, min(100, score)):.0f}%;background:var(--{cls})'></i></span>{score} %"


def render_html(d: Data, rv: Review, title: str) -> str:
    s, sm, cur = d.settings, summary(d, rv), d.settings.currency
    m = lambda x: money(x or 0, cur)  # noqa: E731
    h = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>",
         f"<h1>{e(title)}</h1><p class='muted'>Review of {_day(s.review_date)} · {sm['entitlements']} entitlements of {sm['users']} people on "
         f"{sm['packages']} packages" + (f" · invoice cut-off {_day(s.invoice_cutoff)}" if s.invoice_cutoff else "") + " · "
         + ", ".join(f"{FILES[k]} ({v})" for k, v in d.sources.items()) + "</p>",
         f"<span class='overall {rv.status.lower()}'>{rv.status} · clean entitlements {rv.score} %</span>"
         + (f" <span class='muted'>{e(_trend(d, rv))}</span>" if _trend(d, rv) else ""), "<div class='tiles'>"]
    tiles = [("Clean entitlements", f"{rv.score} %"), ("Cost a month", m(rv.cost)), ("Saving a month", m(rv.saving)), ("To switch off", sm["switch_off"]),
             ("Leavers still entitled", sm["leavers"]), ("Idle packages", sm["idle_packages"]), ("Red findings", sm["red"]), ("Decisions", sm["decisions"])]
    h += [f"<div class='tile'><span class='muted'>{e(k)}</span><b>{e(str(v))}</b></div>" for k, v in tiles] + ["</div>"]
    h.append("<h2>Decisions</h2>")
    h.append(_table(["Decision", "Detail", "Owner", "Due"], [f"<tr><td><b>{e(x['decision'])}</b></td><td class='brk'>{e(x['detail'])}</td>"
                    f"<td>{e(x['owner'])}</td><td class='num'>{_day(x['due'])}</td></tr>" for x in rv.decisions], "No decisions this time."))
    h.append(f"<h2>Switch off before the cut-off <span class='muted'>({len(rv.switch_off)} · {e(m(rv.saving))} a month)</span></h2>")
    h.append(_table(["Person", "Platform", "Package", "Why", "Saving a month"], [f"<tr><td>{e(r['name'] or r['user'])}</td><td>{e(r['platform'])}</td>"
                    f"<td>{e(r['package'])}</td><td>{e(r['reason'])}</td><td class='num'>{e(m(r['monthly_saving']))}</td></tr>"
                    for r in rv.switch_off], "Nothing to switch off."))
    for area, label in AREAS.items():
        fs = [f for f in rv.findings if f.area == area]
        h.append(f"<h2>{e(label)} <span class='muted'>({len(fs)})</span></h2>")
        h.append(_table(["", "Code", "Finding", "Action", "Owner", "Due"], [f"<tr><td>{_pill(f.severity)}</td><td class='num'>{e(f.code)}</td>"
                        f"<td class='brk'>{e(f.text)}</td><td class='fix'>{e(f.action)}</td><td>{e(f.owner)}</td><td class='num'>{_day(f.due)}</td></tr>"
                        for f in fs], "Nothing to report."))
    h.append("<h2>Packages: cost and real use</h2>")
    h.append(_table(["Platform", "Package", "Content", "Fee basis", "Fee", "Entitled", "Used", "Apps", "Cost a month"],
                    [f"<tr><td>{e(p['platform'])}</td><td>{e(p['package'])}</td><td>{e(p['content'])} {e(p['level'])}</td><td>{e(p['basis'])}</td>"
                     f"<td class='num'>{e(m(p['fee']))}</td><td class='num'>{p['entitled']}</td><td class='num'>{p['used']}</td><td class='num'>{p['apps']}</td>"
                     f"<td class='num'>{e(m(p['monthly_cost']))}</td></tr>" for p in rv.packages], "No package list (packages.csv)."))
    h.append("<h2>Invoice against entitlements and declarations</h2>")
    h.append(_table(["Platform", "Package", "Billed", "Declared", "Entitled", "Difference", "A month"],
                    [f"<tr><td>{e(r['platform'])}</td><td>{e(r['package'])}</td><td class='num'>{_g(r['billed'])}</td>"
                     f"<td class='num'>{_g(r['declared'])}</td><td class='num'>{r['entitled']}</td>"
                     f"<td class='num'>{e(r['difference'])}</td><td class='num'>{e(m(r['amount'])) if r['amount'] != '' else ''}</td></tr>" for r in rv.invoice],
                    "No invoice (invoice.csv)."))
    h.append("<h2>Non-display applications</h2>")
    h.append(_table(["Application", "Platform", "Packages", "Owner", "Last read", "State"], [f"<tr><td>{e(a['name'])}</td><td>{e(a['platform'])}</td>"
                    f"<td class='brk'>{e(a['packages'])}</td><td>{e(a['owner'] or '—')}</td><td class='num'>{e(a['last_used'] or 'never')}</td>"
                    f"<td>{e(a['state'])}</td></tr>" for a in rv.apps], "No applications (applications.csv)."))
    h.append("<h2>Desks</h2>")
    h.append(_table(["Desk", "People", "Entitlements", "Cost a month", "To switch off", "Saving", "Clean"], [f"<tr><td>{e(g['desk'])}</td>"
                    f"<td class='num'>{g['users']}</td><td class='num'>{g['entitlements']}</td><td class='num'>{e(m(g['monthly_cost']))}</td>"
                    f"<td class='num'>{g['to_switch_off']}</td><td class='num'>{e(m(g['monthly_saving']))}</td><td>{_bar(g['score'], s)}</td></tr>"
                    for g in rv.desks]))
    h.append(f"<footer class='muted'>Unused: no use in {s.unused_days} days; new entitlements may stay unused for {s.grace_days} days. Fees are this "
             "organisation's own contract figures (packages.csv), the cut-off its vendors' notice date (settings.json). A clean entitlement has no "
             "finding.</footer></main></body></html>")
    return "\n".join(h)
