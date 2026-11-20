"""The fictional demo: Woodgrove Securities, a broker with its trading floor in Madrid, and its market data entitlement review
on Friday 20 November 2026, five days before the vendors' cut-off for the December invoice. 34 people on 6 desks, 12
packages on LSEG RTDS and Bloomberg B-PIPE, 4 applications that read data without a screen. Every name, package, fee and
date is made up (the fees are not any vendor's prices); the problems are placed on purpose among entitlements that are fine.
The output is deterministic: the same files every run."""
from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

REVIEW_DATE = date(2026, 11, 20)
CUTOFF = "2026-11-25"

PACKAGES = [  # Platform, Package, Content, Level, FeeBasis, MonthlyFee, NonDisplayLicence
    ("LSEG RTDS", "L-EQEU1", "European equities", "L1", "user", 60, "yes"),
    ("LSEG RTDS", "L-EQEU2", "European equities", "L2 depth", "user", 140, "no"),
    ("LSEG RTDS", "L-GOVEU", "Eurozone government bonds", "L1", "user", 95, "no"),
    ("LSEG RTDS", "L-IRS", "EUR swap composites", "L1", "user", 120, "yes"),
    ("LSEG RTDS", "L-FX", "FX spot composite", "L1", "user", 45, "no"),
    ("LSEG RTDS", "L-CMD", "Commodity futures", "L1", "user", 70, "no"),
    ("Bloomberg B-PIPE", "B-EQEU1", "European equities", "L1", "user", 55, "no"),
    ("Bloomberg B-PIPE", "B-GOVEU", "Eurozone government bonds", "L1", "user", 110, "no"),
    ("Bloomberg B-PIPE", "B-IRS", "EUR swap composites", "L1", "user", 130, "yes"),
    ("Bloomberg B-PIPE", "B-CDS", "Credit indices", "L1", "user", 150, "yes"),
    ("Bloomberg B-PIPE", "B-USTSY", "US Treasuries", "L1", "user", 85, "no"),
    ("Bloomberg B-PIPE", "B-FX", "FX spot composite", "L1", "user", 40, "no"),
]

DESKS = [  # Desk, Allowed, Head
    ("Rates", "L-IRS; B-IRS; L-GOVEU; L-FX; B-USTSY", "Marta Alonso"),
    ("Government bonds", "L-GOVEU; B-GOVEU; B-USTSY; L-FX", "Iker Sarasola"),
    ("Credit", "B-CDS; B-GOVEU; L-EQEU1", "Paula Requena"),
    ("Equities sales", "L-EQEU1; L-EQEU2; B-EQEU1", "Tomás Vidal"),
    ("FX", "L-FX; B-FX; L-CMD", "Sara Lozano"),
    ("Risk", "L-IRS; L-GOVEU; B-CDS; L-FX", "Diego Castaño"),
    ("Operations", "L-FX", "Javier Cano"),
]

STANDARD = {"Rates": ["L-IRS", "L-GOVEU", "L-FX"], "Government bonds": ["L-GOVEU", "B-USTSY", "L-FX"], "Credit": ["B-CDS", "B-GOVEU"],
            "Equities sales": ["L-EQEU1", "B-EQEU1"], "FX": ["B-FX"], "Risk": ["L-IRS", "B-CDS"]}

USERS = [  # User, Name, Department, Desk, Enabled, LastLogon, LeaveDate
    ("malonso", "Marta Alonso", "Trading", "Rates", "True", "2026-11-20", ""),
    ("jbermejo", "Jorge Bermejo", "Trading", "Rates", "True", "2026-11-20", ""),
    ("cnavarro", "Carlos Navarro", "Trading", "Rates", "False", "2026-10-30", "2026-10-30"),
    ("aruiz", "Alba Ruiz", "Trading", "Rates", "True", "2026-11-19", ""),
    ("pmolina", "Pablo Molina", "Trading", "Rates", "True", "2026-11-20", ""),
    ("ehidalgo", "Elena Hidalgo", "Trading", "Rates", "True", "2026-11-20", ""),
    ("isarasola", "Iker Sarasola", "Trading", "Government bonds", "True", "2026-11-20", ""),
    ("ngallego", "Nerea Gallego", "Trading", "Government bonds", "True", "2026-11-20", ""),
    ("rpastor", "Raúl Pastor", "Trading", "Government bonds", "True", "2026-11-18", ""),
    ("lcampos", "Laura Campos", "Trading", "Government bonds", "True", "2026-11-20", ""),
    ("vrico", "Víctor Rico", "Trading", "Government bonds", "True", "2026-11-20", ""),
    ("prequena", "Paula Requena", "Trading", "Credit", "True", "2026-11-20", ""),
    ("aquintana", "Andrés Quintana", "Trading", "Credit", "True", "2026-11-20", ""),
    ("mrey", "Mónica Rey", "Trading", "Credit", "True", "2026-11-20", ""),
    ("fsoler", "Fernando Soler", "Trading", "Credit", "True", "2026-11-19", ""),
    ("tvidal", "Tomás Vidal", "Sales", "Equities sales", "True", "2026-11-20", ""),
    ("lferrer", "Lucía Ferrer", "Sales", "Equities sales", "False", "2026-09-12", ""),
    ("bortiz", "Beatriz Ortiz", "Sales", "Equities sales", "True", "2026-11-20", ""),
    ("gmarin", "Gonzalo Marín", "Sales", "Equities sales", "True", "2026-11-20", ""),
    ("cdelgado", "Clara Delgado", "Sales", "Equities sales", "True", "2026-11-20", ""),
    ("hprieto", "Hugo Prieto", "Sales", "Equities sales", "True", "2026-11-17", ""),
    ("slozano", "Sara Lozano", "Trading", "FX", "True", "2026-11-20", ""),
    ("dmendez", "Daniel Méndez", "Trading", "FX", "True", "2026-11-20", ""),
    ("ajimenez", "Ana Jiménez", "Trading", "FX", "True", "2026-11-20", ""),
    ("oparra", "Óscar Parra", "Trading", "FX", "True", "2026-11-20", ""),
    ("ivaldes", "Irene Valdés", "Trading", "FX", "True", "2026-11-20", ""),
    ("dcastano", "Diego Castaño", "Risk", "Risk", "True", "2026-11-20", ""),
    ("rsanz", "Rocío Sanz", "Risk", "Risk", "True", "2026-11-20", ""),
    ("mvega", "Miguel Vega", "Risk", "Risk", "True", "2026-11-20", ""),
    ("cbravo", "Cristina Bravo", "Risk", "Risk", "True", "2026-11-13", ""),
    ("jcano", "Javier Cano", "Operations", "Operations", "True", "2026-11-20", ""),
    ("nfuentes", "Noelia Fuentes", "Operations", "Operations", "True", "2026-11-20", ""),
    ("eiglesias", "Eva Iglesias", "Market data", "Market data", "True", "2026-11-20", ""),
    ("rmartos", "Rubén Martos", "IT", "IT", "True", "2026-11-20", ""),
]

# (user, package): (granted, approved by, last used) for the entitlements that do not follow the desk's usual pattern
EXTRA = {
    ("cnavarro", "B-IRS"): ("2025-05-12", "Marta Alonso", "2026-10-29"),
    ("lferrer", "L-EQEU2"): ("2025-03-03", "Tomás Vidal", "2026-09-11"),
    ("trd-test01", "L-IRS"): ("2026-02-16", "", "2026-03-04"),
    ("trd-test01", "B-IRS"): ("2026-02-16", "", "2026-03-04"),
    ("pmolina", "B-IRS"): ("2025-11-03", "Marta Alonso", "2026-07-21"),
    ("ehidalgo", "B-USTSY"): ("2026-07-06", "Marta Alonso", ""),
    ("vrico", "B-GOVEU"): ("2026-01-12", "Iker Sarasola", "2026-08-27"),
    ("lcampos", "B-GOVEU"): ("2025-09-15", "Iker Sarasola", "2026-11-19"),
    ("rpastor", "B-GOVEU"): ("2025-09-15", "Iker Sarasola", "2026-09-30"),
    ("oparra", "L-FX"): ("2025-06-02", "Sara Lozano", "2026-06-30"),
    ("ivaldes", "L-FX"): ("2025-06-02", "Sara Lozano", "2026-11-20"),
    ("dmendez", "L-CMD"): ("2025-04-07", "Sara Lozano", "2026-07-02"),
    ("ajimenez", "L-CMD"): ("2025-04-07", "Sara Lozano", "2026-06-18"),
    ("bortiz", "L-EQEU2"): ("2025-10-06", "Tomás Vidal", "2026-11-20"),
    ("gmarin", "L-EQEU2"): ("2025-10-06", "Tomás Vidal", "2026-11-19"),
    ("tvidal", "L-EQEU2"): ("2025-10-06", "Tomás Vidal", "2026-11-20"),
    ("cdelgado", "L-EQEU2"): ("2026-03-09", "", "2026-11-18"),
    ("hprieto", "B-CDS"): ("2026-05-04", "", "2026-11-10"),
    ("nfuentes", "L-EQEU2"): ("2026-04-13", "Eva Iglesias", "2026-11-12"),
    ("cbravo", "L-GOVEU"): ("2026-02-02", "Diego Castaño", "2026-08-05"),
    ("eiglesias", "L-EQEU1"): ("2024-11-04", "Eva Iglesias", "2026-11-20"),
    ("eiglesias", "B-EQEU1"): ("2024-11-04", "Eva Iglesias", "2026-11-20"),
    ("rmartos", "L-FX"): ("2025-01-20", "Eva Iglesias", "2026-11-18"),
}
DROP = {("vrico", "L-GOVEU")}          # takes Eurozone bonds from Bloomberg only

APPS = [  # App, Name, Platform, Packages, Owner, LastUsed
    ("APP-PRC", "Bond pricing engine", "Bloomberg B-PIPE", "B-GOVEU; B-USTSY", "Iker Sarasola", "2026-11-20"),
    ("APP-CURVE", "Swap curve builder", "LSEG RTDS", "L-IRS", "Marta Alonso", "2026-11-20"),
    ("APP-SPRD", "Credit spread monitor", "Bloomberg B-PIPE", "B-CDS", "", "2026-11-20"),
    ("APP-RISKOLD", "Legacy risk feed", "LSEG RTDS", "L-IRS; L-GOVEU", "Diego Castaño", "2026-08-14"),
]

INVOICE = [  # Platform, Package, BilledUnits, DeclaredUnits
    ("LSEG RTDS", "L-EQEU1", 7, 7), ("LSEG RTDS", "L-EQEU2", 4, 4), ("LSEG RTDS", "L-GOVEU", 11, 11), ("LSEG RTDS", "L-IRS", 11, 11),
    ("LSEG RTDS", "L-FX", 14, 14), ("LSEG RTDS", "L-CMD", 2, 2),
    ("Bloomberg B-PIPE", "B-EQEU1", 7, 7), ("Bloomberg B-PIPE", "B-GOVEU", 7, 7), ("Bloomberg B-PIPE", "B-IRS", 3, 3),
    ("Bloomberg B-PIPE", "B-CDS", 11, 11), ("Bloomberg B-PIPE", "B-USTSY", 6, 6), ("Bloomberg B-PIPE", "B-FX", 5, 5),
]

SETTINGS = {
    "organisation": "Woodgrove Securities",
    "review_date": REVIEW_DATE.isoformat(),
    "invoice_cutoff": CUTOFF,
    "currency": "EUR",
    "unused_days": 90,
    "grace_days": 30,
    "app_unused_days": 30,
    "previous_score": 71.4,
    "owners": {"mdm": "Eva Iglesias (Market data)", "platform": "Rubén Martos (Market data platform)",
               "compliance": "Alicia Herrero (Compliance)", "procurement": "Luis Romero (Vendor management)"},
}

PLATFORM = {p[1]: p[0] for p in PACKAGES}


def entitlements() -> list[tuple]:
    rnd = random.Random(59)
    rows = []
    for u, _, _, desk, *_ in USERS:
        for pk in STANDARD.get(desk, []):
            if (u, pk) in DROP:
                continue
            granted = date(2024, 1, 8) + timedelta(days=rnd.randrange(0, 600))
            last = REVIEW_DATE - timedelta(days=rnd.choice([0, 0, 0, 1, 1, 2, 3, 6]))
            rows.append([u, pk, granted.isoformat(), next(h for dk, _, h in DESKS if dk == desk), last.isoformat()])
    for (u, pk), (g, a, last) in EXTRA.items():
        rows.append([u, pk, g, a, last])
    # the leavers stopped using everything on their last day
    for u, _, _, _, en, logon, leave in USERS:
        if en == "False":
            for r in rows:
                if r[0] == u and r[4] > logon:
                    r[4] = logon
    out = [(PLATFORM[pk], u, pk, g, a, last) for u, pk, g, a, last in rows]
    return sorted(out, key=lambda r: (r[0], r[2], r[1]))


def _csv(path: Path, header: list[str], rows: list) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def write(folder: Path) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    _csv(folder / "entitlements.csv", ["Platform", "User", "Package", "GrantedOn", "ApprovedBy", "LastUsed"], entitlements())
    _csv(folder / "users.csv", ["User", "Name", "Department", "Desk", "Enabled", "LastLogon", "LeaveDate"], USERS)
    _csv(folder / "packages.csv", ["Platform", "Package", "Content", "Level", "FeeBasis", "MonthlyFee", "NonDisplayLicence"], PACKAGES)
    _csv(folder / "applications.csv", ["App", "Name", "Platform", "Packages", "Owner", "LastUsed"], APPS)
    _csv(folder / "invoice.csv", ["Platform", "Package", "BilledUnits", "DeclaredUnits"], INVOICE)
    _csv(folder / "desks.csv", ["Desk", "Allowed", "Head"], DESKS)
    (folder / "settings.json").write_text(json.dumps(SETTINGS, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return folder
