"""The review. For every entitlement on LSEG RTDS (DACS) and Bloomberg B-PIPE (EMRS): is the person still here and known to
the directory, has it been used, was it approved, does their desk's policy allow it, and is the same content paid twice on
both platforms. Then per package: what it costs, who really uses it, whether anybody uses it at all; the invoice against what
is entitled and declared; and the applications that read data without a screen against the non-display licences held. Each
finding has a severity, an owner and a due date (what saves money is due before the invoice cut-off); a clean score per
entitlement and desk; the switch-off list with its monthly saving; and decisions."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from .model import Data, Entitlement, key

AREAS = {"people": "Who is entitled", "use": "Use", "invoice": "Invoice and declarations", "apps": "Non-display applications"}
SYMBOL = {"EUR": "€", "GBP": "£", "USD": "$", "CHF": "CHF "}
REMOVE = ("LEAVER", "UNKNOWN-USER", "UNUSED", "NEVER-USED", "DUPLICATE")


@dataclass
class Finding:
    code: str
    severity: str
    area: str
    subject: str
    text: str
    items: list[str] = field(default_factory=list)       # entitlement refs (platform:user:package) or package / app ids
    owner: str = ""
    due: date | None = None
    action: str = ""
    saving: float = 0.0                                  # per month


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    entitlements: list[dict] = field(default_factory=list)
    packages: list[dict] = field(default_factory=list)
    invoice: list[dict] = field(default_factory=list)
    switch_off: list[dict] = field(default_factory=list)
    desks: list[dict] = field(default_factory=list)
    apps: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)
    score: float = 0.0
    status: str = "GREEN"
    cost: float = 0.0                                    # per month, what the entitlements cost
    saving: float = 0.0                                  # per month, what the switch-off list saves


def ref(e: Entitlement) -> str:
    return f"{e.platform}:{e.user}:{e.package}"


def pl(n: int, word: str, plural: str | None = None) -> str:
    return f"{n:g} {word if n == 1 else plural or word + 's'}"


def money(x: float, cur: str = "EUR") -> str:
    return f"{SYMBOL.get(cur, cur + ' ')}{x:,.0f}"


def _int(x):
    return int(x) if x is not None and float(x).is_integer() else x


def _due(rd: date, sev: str) -> date:
    return rd + timedelta(days=14 if sev == "RED" else 45)


def review(d: Data) -> Review:
    s, rd = d.settings, d.settings.review_date
    cutoff = s.invoice_cutoff or _due(rd, "RED")
    cur, own = s.currency, s.owners
    rv = Review()
    users = {key(u.user): u for u in d.users}
    pkgs = {(p.platform, key(p.package)): p for p in d.packages}
    desks = {key(x.desk): x for x in d.desks}
    flags: dict[str, list[str]] = defaultdict(list)       # entitlement ref -> codes

    def add(f: Finding):
        f.due = f.due or _due(rd, f.severity)
        rv.findings.append(f)
        for i in f.items:
            flags[i].append(f.code)

    def fee(e: Entitlement) -> float:
        p = pkgs.get((e.platform, key(e.package)))
        return (p.fee or 0.0) if p and p.basis != "enterprise" else 0.0

    def used(x: date | None, days: int) -> bool:
        return x is not None and (rd - x).days <= days

    def who(u: str) -> str:
        x = users.get(key(u))
        return f"{x.name} ({u})" if x and x.name else u

    by_user: dict[str, list[Entitlement]] = defaultdict(list)
    for e in d.entitlements:
        by_user[key(e.user)].append(e)

    # --- people: leavers, unknown accounts, approval and desk policy
    for uk, es in sorted(by_user.items()):
        u, name = users.get(uk), who(es[0].user)
        cost = sum(fee(e) for e in es)
        if d.users and u is None:
            add(Finding("UNKNOWN-USER", "RED", "people", es[0].user, f"{name} is entitled to {pl(len(es), 'package')} and is not in the directory",
                        [ref(e) for e in es], own["mdm"], cutoff, "Find who uses the account; switch it off if nobody does", cost))
        elif u and (not u.enabled or (u.leave and u.leave <= rd)):
            when = f"left on {u.leave:%d %b %Y}" if u.leave and u.leave <= rd else "account disabled"
            add(Finding("LEAVER", "RED", "people", u.user, f"{name}: {when}, still entitled to {pl(len(es), 'package')} ({money(cost, cur)} a month)",
                        [ref(e) for e in es], own["mdm"], cutoff, "Remove every entitlement and add market data to the leaver checklist", cost))
        missing = [e for e in es if not e.approver]
        if missing:
            add(Finding("NO-APPROVAL", "AMBER", "people", es[0].user, f"{name}: {pl(len(missing), 'entitlement')} with no recorded approval: "
                        + ", ".join(e.package for e in missing), [ref(e) for e in missing], (desks.get(key(u.desk)).head if u and desks.get(key(u.desk)) else "") or own["mdm"],
                        action="Get the desk head's approval or remove it"))
        if u and desks.get(key(u.desk)):
            allowed = {key(a) for a in desks[key(u.desk)].allowed}
            out = [e for e in es if key(e.package) not in allowed]
            if out:
                add(Finding("OUT-OF-POLICY", "AMBER", "people", u.user, f"{name} ({u.desk}): {', '.join(e.package for e in out)} not in the desk's policy",
                            [ref(e) for e in out], desks[key(u.desk)].head or own["mdm"], action="Desk head to justify and add it to the policy, or remove it",
                            saving=sum(fee(e) for e in out)))

    # --- use: unused, never used, the same content on both platforms
    for uk, es in sorted(by_user.items()):
        name = who(es[0].user)
        gone = {ref(e) for e in es if any(c in ("LEAVER", "UNKNOWN-USER") for c in flags.get(ref(e), []))}
        never = [e for e in es if e.last_used is None and ref(e) not in gone and (e.granted is None or (rd - e.granted).days > s.grace_days)]
        idle = [e for e in es if e.last_used is not None and not used(e.last_used, s.unused_days) and ref(e) not in gone]
        if never:
            add(Finding("NEVER-USED", "AMBER", "use", es[0].user, f"{name}: never used " + ", ".join(e.package for e in never),
                        [ref(e) for e in never], own["mdm"], cutoff, "Switch off before the invoice cut-off", sum(fee(e) for e in never)))
        if idle:
            add(Finding("UNUSED", "AMBER", "use", es[0].user, f"{name}: not used in {s.unused_days} days: "
                        + ", ".join(f"{e.package} (last {e.last_used:%d %b})" for e in idle), [ref(e) for e in idle], own["mdm"], cutoff,
                        "Switch off before the invoice cut-off", sum(fee(e) for e in idle)))
        content = defaultdict(list)
        for e in es:
            p = pkgs.get((e.platform, key(e.package)))
            if p and p.content and ref(e) not in gone:
                content[(key(p.content), key(p.level))].append(e)
        for _, pair in sorted(content.items()):
            plats = {e.platform for e in pair}
            if len(plats) < 2:
                continue
            ranked = sorted(pair, key=lambda e: (e.last_used or date.min, e.platform), reverse=True)
            drop = [e for e in ranked[1:] if not used(e.last_used, s.unused_days) or (ranked[0].last_used and e.last_used and
                                                                                    (ranked[0].last_used - e.last_used).days > 30)]
            drop = [e for e in drop if not any(c in ("UNUSED", "NEVER-USED") for c in flags.get(ref(e), []))]
            if drop:
                p = pkgs[(ranked[0].platform, key(ranked[0].package))]
                add(Finding("DUPLICATE", "AMBER", "use", es[0].user, f"{name}: {p.content} {p.level} on both platforms; uses {ranked[0].platform}, "
                            + ", ".join(f"{e.platform} {e.package}" for e in drop) + " is spare", [ref(e) for e in drop], own["mdm"], cutoff,
                            "Keep the one in use, switch off the other", sum(fee(e) for e in drop)))

    # --- packages: cost, real use, idle packages, unknown packages
    ents = defaultdict(list)
    for e in d.entitlements:
        ents[(e.platform, key(e.package))].append(e)
    app_pk = defaultdict(list)
    for a in d.apps:
        for x in a.packages:
            app_pk[(a.platform, key(x))].append(a)
    if d.packages:
        unknown = sorted({(e.platform, e.package) for e in d.entitlements if (e.platform, key(e.package)) not in pkgs})
        for plat, name in unknown:
            es = ents[(plat, key(name))]
            add(Finding("PKG-UNKNOWN", "AMBER", "invoice", f"{plat}/{name}", f"{plat} {name}: {pl(len(es), 'entitlement')} for a package with no fee in packages.csv",
                        [ref(e) for e in es], own["procurement"], action="Add it to the package list with its contract fee"))
    for p in sorted(d.packages, key=lambda p: (p.platform, p.package)):
        es = ents.get((p.platform, key(p.package)), [])
        active = [e for e in es if used(e.last_used, s.unused_days)]
        apps = app_pk.get((p.platform, key(p.package)), [])
        live_apps = [a for a in apps if used(a.last_used, s.app_unused_days)]
        cost = (p.fee or 0.0) if p.basis == "enterprise" else (p.fee or 0.0) * len(es)
        rv.cost += cost
        if es and not active and not live_apps:
            add(Finding("PKG-IDLE", "AMBER", "use", f"{p.platform}/{p.package}", f"{p.platform} {p.package} ({p.content} {p.level}): {len(es)} "
                        f"entitled, nobody used it in {s.unused_days} days, no application reads it ({money(cost, cur)} a month)",
                        [ref(e) for e in es] or [f"{p.platform}/{p.package}"], own["procurement"], cutoff, "Cancel the package with the vendor", cost))
        rv.packages.append({"platform": p.platform, "package": p.package, "content": p.content, "level": p.level, "basis": p.basis,
                            "fee": p.fee or 0.0, "entitled": len(es), "used": len(active), "apps": len(apps), "monthly_cost": round(cost, 2),
                            "non_display_licence": "yes" if p.non_display else "no"})

    # --- the invoice against entitlements and declarations
    for ln in sorted(d.invoice, key=lambda x: (x.platform, x.package)):
        p = pkgs.get((ln.platform, key(ln.package)))
        es = ents.get((ln.platform, key(ln.package)), [])
        n, f_ = len(es), (p.fee or 0.0) if p else 0.0
        declared = ln.declared if ln.declared is not None else ln.units
        row = {"platform": ln.platform, "package": ln.package, "billed": _int(ln.units), "declared": _int(ln.declared), "entitled": n, "difference": "", "amount": ""}
        if p and p.basis != "enterprise" and ln.units is not None and ln.units > n:
            extra = ln.units - n
            row.update(difference=f"+{extra:g} billed", amount=round(extra * f_, 2))
            add(Finding("INV-OVER", "AMBER", "invoice", f"{ln.platform}/{ln.package}", f"{ln.platform} {ln.package}: billed for {ln.units:g}, "
                        f"{n} entitled ({money(extra * f_, cur)} a month too much)", [f"{ln.platform}/{ln.package}"], own["procurement"],
                        action="Claim a credit and correct the count with the vendor", saving=extra * f_))
        elif p and p.basis != "enterprise" and declared is not None and declared < n:
            short = n - declared
            row.update(difference=f"-{short:g} declared", amount=round(short * f_, 2))
            add(Finding("INV-UNDER", "RED", "invoice", f"{ln.platform}/{ln.package}", f"{ln.platform} {ln.package}: {declared:g} declared, {n} people "
                        "can see it in the entitlement system: an audit would find the difference", [f"{ln.platform}/{ln.package}"], own["compliance"],
                        action="Remove what should not be there, then declare the rest"))
        rv.invoice.append(row)

    # --- applications that read data with no screen
    pk_by = {(p.platform, key(p.package)): p for p in d.packages}
    for a in sorted(d.apps, key=lambda a: a.id):
        no_lic = [x for x in a.packages if (a.platform, key(x)) in pk_by and not pk_by[(a.platform, key(x))].non_display]
        live = used(a.last_used, s.app_unused_days)
        if no_lic and live:
            add(Finding("APP-NONDISPLAY", "RED", "apps", a.id, f"{a.name} reads {', '.join(no_lic)} without a screen and there is no non-display "
                        "licence for it", [a.id], own["compliance"], action="Get the non-display licence or stop the feed into the application"))
        if not a.owner:
            add(Finding("APP-NO-OWNER", "AMBER", "apps", a.id, f"{a.name}: no business owner for an application that consumes market data", [a.id],
                        own["platform"], action="Name a business owner"))
        if not live:
            add(Finding("APP-IDLE", "AMBER", "apps", a.id, f"{a.name}: " + (f"last read data on {a.last_used:%d %b %Y}" if a.last_used else "never read data")
                        + f" ({pl(len(a.packages), 'package')})", [a.id], a.owner or own["platform"], action="Retire the application's entitlement"))
        rv.apps.append({"app": a.id, "name": a.name, "platform": a.platform, "packages": "; ".join(a.packages), "owner": a.owner,
                        "last_used": a.last_used.isoformat() if a.last_used else "", "state": "no licence" if no_lic and live else "idle" if not live else "ok"})

    # --- every entitlement with its verdict, and the switch-off list
    for e in sorted(d.entitlements, key=lambda e: (key(e.user), e.platform, e.package)):
        u = users.get(key(e.user))
        codes = sorted(set(flags.get(ref(e), [])))
        verdict = "remove" if any(c in REMOVE for c in codes) or "PKG-IDLE" in codes else "review" if codes else "keep"
        rv.entitlements.append({"platform": e.platform, "user": e.user, "name": u.name if u else "", "desk": u.desk if u else "", "package": e.package,
                                "granted": e.granted.isoformat() if e.granted else "", "approved_by": e.approver,
                                "last_used": e.last_used.isoformat() if e.last_used else "", "monthly_fee": fee(e), "verdict": verdict,
                                "findings": " ".join(codes)})
        if verdict == "remove":
            why = next(c for c in REMOVE + ("PKG-IDLE",) if c in codes)
            rv.switch_off.append({"platform": e.platform, "user": e.user, "name": u.name if u else "", "package": e.package, "reason": why,
                                  "monthly_saving": fee(e), "by": cutoff.isoformat()})
    rv.switch_off.sort(key=lambda r: (REMOVE.index(r["reason"]) if r["reason"] in REMOVE else 9, -r["monthly_saving"], r["user"], r["package"]))
    rv.saving = round(sum(r["monthly_saving"] for r in rv.switch_off), 2)
    total = len(rv.entitlements)
    rv.score = round(100 * sum(1 for r in rv.entitlements if r["verdict"] == "keep") / total, 1) if total else 100.0

    agg = defaultdict(list)
    for r in rv.entitlements:
        agg[r["desk"] or "(not in the directory)"].append(r)
    for k, rows in sorted(agg.items(), key=lambda kv: (sum(r["verdict"] == "keep" for r in kv[1]) / len(kv[1]), kv[0])):
        rv.desks.append({"desk": k, "users": len({r["user"] for r in rows}), "entitlements": len(rows),
                         "monthly_cost": round(sum(r["monthly_fee"] for r in rows), 2),
                         "to_switch_off": sum(1 for r in rows if r["verdict"] == "remove"),
                         "monthly_saving": round(sum(r["monthly_fee"] for r in rows if r["verdict"] == "remove"), 2),
                         "score": round(100 * sum(r["verdict"] == "keep" for r in rows) / len(rows), 1)})

    # --- decisions
    if rv.switch_off:
        users_n = len({r["user"] for r in rv.switch_off})
        rv.decisions.append({"decision": f"Switch off {pl(len(rv.switch_off), 'entitlement')} of {pl(users_n, 'person', 'people')} before the invoice cut-off",
                             "detail": f"saves {money(rv.saving, cur)} a month ({money(rv.saving * 12, cur)} a year): leavers, unknown accounts, unused, "
                                       "never used and duplicates (switch-off.csv)", "owner": own["mdm"], "due": cutoff})
    idle = [f for f in rv.findings if f.code == "PKG-IDLE"]
    if idle:
        rv.decisions.append({"decision": f"Cancel {pl(len(idle), 'package')} nobody uses", "detail": ", ".join(f.subject for f in idle),
                             "owner": own["procurement"], "due": cutoff})
    under = [f for f in rv.findings if f.code == "INV-UNDER"]
    if under:
        rv.decisions.append({"decision": f"Correct the declaration of {pl(len(under), 'package')}", "detail": ", ".join(f.subject for f in under)
                             + ": clean up first, then declare what is left", "owner": own["compliance"], "due": _due(rd, "RED")})
    nd = [f for f in rv.findings if f.code == "APP-NONDISPLAY"]
    if nd:
        rv.decisions.append({"decision": f"Licence or stop {pl(len(nd), 'application')} reading data without a non-display licence",
                             "detail": ", ".join(next(x.name for x in d.apps if x.id == f.subject) for f in nd), "owner": own["compliance"], "due": _due(rd, "RED")})
    over = [f for f in rv.findings if f.code == "INV-OVER"]
    if over:
        rv.decisions.append({"decision": f"Claim a credit on {pl(len(over), 'invoice line')}", "detail": ", ".join(f.subject for f in over)
                             + f" ({money(sum(f.saving for f in over), cur)} a month)", "owner": own["procurement"], "due": _due(rd, "AMBER")})
    pol = sorted({f.subject for f in rv.findings if f.code in ("OUT-OF-POLICY", "NO-APPROVAL")})
    if pol:
        rv.decisions.append({"decision": f"Desk heads to approve or remove the entitlements of {pl(len(pol), 'person', 'people')} outside policy or with no approval",
                             "detail": ", ".join(who(x) for x in pol), "owner": own["mdm"], "due": _due(rd, "AMBER")})

    red = any(f.severity == "RED" for f in rv.findings)
    amber = any(f.severity == "AMBER" for f in rv.findings)
    rv.status = "RED" if red or rv.score < s.score_red else "AMBER" if amber or rv.score < s.score_amber else "GREEN"
    rv.findings.sort(key=lambda f: ({"RED": 0, "AMBER": 1}[f.severity], list(AREAS).index(f.area), f.code, f.subject))
    rv.cost = round(rv.cost, 2)
    return rv


def summary(d: Data, rv: Review) -> dict:
    from collections import Counter
    c = Counter(f.code for f in rv.findings)
    return {"status": rv.status, "score": rv.score, "previous": d.settings.previous_score, "entitlements": len(d.entitlements),
            "users": len({key(e.user) for e in d.entitlements}), "packages": len(d.packages) or len({(e.platform, key(e.package)) for e in d.entitlements}),
            "cost": rv.cost, "saving": rv.saving, "switch_off": len(rv.switch_off), "leavers": c["LEAVER"] + c["UNKNOWN-USER"],
            "idle_packages": c["PKG-IDLE"], "red": sum(1 for f in rv.findings if f.severity == "RED"),
            "amber": sum(1 for f in rv.findings if f.severity == "AMBER"), "decisions": len(rv.decisions)}
