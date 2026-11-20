"""Loading: the entitlements per user and package with their last use (entitlements.csv, from the DACS and EMRS reports), the
directory (users.csv, from Active Directory), the packages with their fee (packages.csv), the applications that read data
without a screen (applications.csv), the vendor invoice (invoice.csv), what each desk may have (desks.csv) and the policy
(settings.json). Forgiving column names, into plain dataclasses. entitlements.csv is required; every other file adds its
checks when it is there."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

ENT_ALIASES = {
    "platform": ["Platform", "Source", "System"],
    "user": ["User", "UserName", "Login", "SamAccountName", "UUID"],
    "package": ["Package", "Product", "Subservice", "EID", "Entitlement"],
    "granted": ["GrantedOn", "Granted on", "Granted", "Created"],
    "approver": ["ApprovedBy", "Approved by", "Approver"],
    "last_used": ["LastUsed", "Last used", "LastAccess", "Last access"],
}
USER_ALIASES = {
    "user": ["User", "SamAccountName", "UserName", "Login"],
    "name": ["Name", "DisplayName"],
    "department": ["Department"],
    "desk": ["Desk", "Team", "Title"],
    "enabled": ["Enabled", "Active"],
    "last_logon": ["LastLogon", "LastLogonDate", "Last logon"],
    "leave": ["LeaveDate", "Leave date", "AccountExpires", "LastDay"],
}
PKG_ALIASES = {
    "platform": ["Platform", "Source"],
    "package": ["Package", "Product", "Subservice", "EID"],
    "content": ["Content", "Description", "Exchange"],
    "level": ["Level", "Depth"],
    "basis": ["FeeBasis", "Fee basis", "Basis"],
    "fee": ["MonthlyFee", "Monthly fee", "Fee", "PricePerUnit"],
    "non_display": ["NonDisplayLicence", "Non-display licence", "NonDisplay", "Non display"],
}
APP_ALIASES = {
    "id": ["App", "Application", "AppId", "Id"],
    "name": ["Name", "Application name"],
    "platform": ["Platform", "Source"],
    "packages": ["Packages", "Package", "Products"],
    "owner": ["Owner", "Business owner"],
    "last_used": ["LastUsed", "Last used"],
}
INV_ALIASES = {
    "platform": ["Platform", "Vendor", "Source"],
    "package": ["Package", "Product", "Line"],
    "units": ["BilledUnits", "Billed units", "Units", "Quantity"],
    "declared": ["DeclaredUnits", "Declared units", "Reported", "Declared"],
}
DESK_ALIASES = {
    "desk": ["Desk", "Team"],
    "allowed": ["Allowed", "Packages", "AllowedPackages"],
    "head": ["Head", "Owner", "DeskHead"],
}
YES = {"yes", "y", "true", "1", "x", "si", "enabled", "active", "held"}
NO = {"no", "n", "false", "0", "none", "-", "n/a", "na", "disabled", "inactive", ""}
FILES = {"entitlements.csv": "Entitlements", "users.csv": "Directory", "packages.csv": "Packages", "applications.csv": "Non-display applications",
         "invoice.csv": "Invoice", "desks.csv": "Desk policy"}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def key(s) -> str:
    return re.sub(r"[^a-z0-9]+", "", _norm(s))


def yes(v) -> bool:
    return _norm(v) in YES


def parse_d(v) -> date | None:
    s = str(v or "").strip()[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y", "%m/%d/%Y %H:%M:%S"):
        try:
            return datetime.strptime(s if "%H" in fmt else s[:10], fmt).date()
        except ValueError:
            pass
    return None


def num(v) -> float | None:
    s = re.sub(r"[^\d,.\-]", "", str(v or ""))
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def platform(v) -> str:
    n = _norm(v)
    if any(w in n for w in ("lseg", "refinitiv", "rtds", "trep", "dacs", "reuters")):
        return "LSEG RTDS"
    if any(w in n for w in ("bloomberg", "b-pipe", "bpipe", "emrs", "bbg")):
        return "Bloomberg B-PIPE"
    return str(v or "").strip() or "?"


@dataclass
class Entitlement:
    platform: str
    user: str
    package: str
    granted: date | None = None
    approver: str = ""
    last_used: date | None = None


@dataclass
class User:
    user: str
    name: str = ""
    department: str = ""
    desk: str = ""
    enabled: bool = True
    last_logon: date | None = None
    leave: date | None = None


@dataclass
class Package:
    platform: str
    package: str
    content: str = ""
    level: str = ""
    basis: str = "user"            # user, device or enterprise
    fee: float | None = None       # this organisation's monthly fee per unit (or per month for enterprise)
    non_display: bool = False      # a non-display licence is held for this package


@dataclass
class App:
    id: str
    name: str = ""
    platform: str = ""
    packages: list[str] = field(default_factory=list)
    owner: str = ""
    last_used: date | None = None


@dataclass
class InvoiceLine:
    platform: str
    package: str
    units: float | None = None
    declared: float | None = None


@dataclass
class Desk:
    desk: str
    allowed: list[str] = field(default_factory=list)
    head: str = ""


@dataclass
class Settings:
    organisation: str = "Your organisation"
    review_date: date = field(default_factory=date.today)
    invoice_cutoff: date | None = None     # the date by which a cancellation must reach the vendor to leave the next invoice
    currency: str = "EUR"
    unused_days: int = 90                  # an entitlement not used for this long is unused
    grace_days: int = 30                   # a new entitlement may stay unused this long
    app_unused_days: int = 30
    score_amber: float = 90.0
    score_red: float = 75.0
    previous_score: float | None = None
    owners: dict = field(default_factory=lambda: {"mdm": "Market data manager", "platform": "Market data platform team",
                                                  "compliance": "Compliance", "procurement": "Vendor management"})


@dataclass
class Data:
    entitlements: list[Entitlement]
    users: list[User] = field(default_factory=list)
    packages: list[Package] = field(default_factory=list)
    apps: list[App] = field(default_factory=list)
    invoice: list[InvoiceLine] = field(default_factory=list)
    desks: list[Desk] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    sources: dict = field(default_factory=dict)


def _read(path: Path) -> list[dict]:
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
    head = text.splitlines()[0] if text else ""
    delim = ";" if head.count(";") > head.count(",") else ","
    return list(csv.DictReader(text.splitlines(), delimiter=delim))


def _rows(path: Path, aliases: dict) -> list[dict]:
    rows = _read(path)
    fields = list(rows[0].keys()) if rows else []
    lower = {_norm(f): f for f in fields if f}
    pick = {}
    for k, names in aliases.items():
        for n in names:
            if _norm(n) in lower:
                pick[k] = lower[_norm(n)]
                break
    return [{k: str(r.get(col) or "").strip() for k, col in pick.items()} for r in rows]


def _list(v) -> list[str]:
    return [x.strip() for x in re.split(r"[;|]+", str(v or "")) if x.strip()]


def _settings(path: Path) -> Settings:
    s = Settings()
    if not path.exists():
        return s
    for k, v in json.loads(path.read_text(encoding="utf-8")).items():
        if k in ("review_date", "invoice_cutoff"):
            setattr(s, k, parse_d(v) or getattr(s, k))
        elif k == "owners" and isinstance(v, dict):
            s.owners.update(v)
        elif hasattr(s, k):
            setattr(s, k, v)
    return s


def _basis(v) -> str:
    n = _norm(v)
    return "device" if n.startswith(("dev", "term", "seat")) else "enterprise" if n.startswith(("ent", "site", "firm", "flat")) else "user"


def load(folder: Path) -> Data:
    folder = Path(folder)
    p = folder / "entitlements.csv"
    if not p.exists():
        raise FileNotFoundError(f"{p} not found: export the entitlements from DACS and EMRS to entitlements.csv (docs/data-format.md)")
    d = Data(entitlements=[], settings=_settings(folder / "settings.json"))
    for r in _rows(p, ENT_ALIASES):
        if not r.get("user") or not r.get("package"):
            continue
        d.entitlements.append(Entitlement(platform(r.get("platform")), r["user"], r["package"], parse_d(r.get("granted")), r.get("approver", ""),
                                          parse_d(r.get("last_used"))))
    d.sources["entitlements.csv"] = len(d.entitlements)
    readers = (
        ("users.csv", USER_ALIASES, d.users, lambda r: User(
            r.get("user", ""), r.get("name", ""), r.get("department", ""), r.get("desk", ""),
            _norm(r.get("enabled")) not in ("no", "n", "false", "0", "disabled", "inactive"), parse_d(r.get("last_logon")), parse_d(r.get("leave")))),
        ("packages.csv", PKG_ALIASES, d.packages, lambda r: Package(
            platform(r.get("platform")), r.get("package", ""), r.get("content", ""), r.get("level", ""), _basis(r.get("basis")), num(r.get("fee")),
            yes(r.get("non_display")))),
        ("applications.csv", APP_ALIASES, d.apps, lambda r: App(
            r.get("id") or r.get("name", ""), r.get("name") or r.get("id", ""), platform(r.get("platform")), _list(r.get("packages")),
            r.get("owner", ""), parse_d(r.get("last_used")))),
        ("invoice.csv", INV_ALIASES, d.invoice, lambda r: InvoiceLine(platform(r.get("platform")), r.get("package", ""), num(r.get("units")),
                                                                      num(r.get("declared")))),
        ("desks.csv", DESK_ALIASES, d.desks, lambda r: Desk(r.get("desk", ""), _list(r.get("allowed")), r.get("head", ""))),
    )
    for name, aliases, target, make in readers:
        f = folder / name
        if f.exists():
            target.extend(x for x in (make(r) for r in _rows(f, aliases)) if any(str(v) for v in vars(x).values() if v not in (True, False)))
            d.sources[name] = len(target)
    return d
