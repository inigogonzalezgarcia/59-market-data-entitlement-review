import csv
import hashlib
import json
from pathlib import Path

from mde import simulate
from mde.checks import review, summary
from mde.cli import OUTPUTS, run
from mde.model import load, num, parse_d, platform

RD = "2026-11-20"
EH = ["Platform", "User", "Package", "GrantedOn", "ApprovedBy", "LastUsed"]
UH = ["User", "Name", "Department", "Desk", "Enabled", "LastLogon", "LeaveDate"]
PH = ["Platform", "Package", "Content", "Level", "FeeBasis", "MonthlyFee", "NonDisplayLicence"]


def write(folder: Path, files: dict, settings: dict | None = None, delimiter: str = ",") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, (header, rows) in files.items():
        with (folder / name).open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter=delimiter)
            w.writerow(header)
            w.writerows(rows)
    (folder / "settings.json").write_text(json.dumps({"organisation": "Test", "review_date": RD, "invoice_cutoff": "2026-11-25", **(settings or {})}))
    return folder


def ent(user="ana", pkg="L-IRS", plat="LSEG RTDS", granted="2025-01-10", by="Head", last=RD):
    return [plat, user, pkg, granted, by, last]


def usr(user="ana", desk="Rates", enabled="True", leave=""):
    return [user, user.title(), "Trading", desk, enabled, RD, leave]


PKGS = [["LSEG RTDS", "L-IRS", "EUR swaps", "L1", "user", "120", "yes"], ["Bloomberg B-PIPE", "B-IRS", "EUR swaps", "L1", "user", "130", "yes"],
        ["LSEG RTDS", "L-FX", "FX spot", "L1", "user", "45", "no"]]


def codes(folder):
    d = load(folder)
    return d, review(d), {f.code for f in review(d).findings}


def test_parsers():
    assert num("1.234,50 €") == 1234.5 and num("1,234.50") == 1234.5 and num("120") == 120.0 and num("") is None
    assert platform("Refinitiv TREP") == "LSEG RTDS" and platform("bbg b-pipe") == "Bloomberg B-PIPE" and platform("Other") == "Other"
    assert str(parse_d("20/11/2026")) == RD and parse_d("") is None


def test_clean_entitlements_have_no_findings(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(), ent("bea")]), "users.csv": (UH, [usr(), usr("bea")]), "packages.csv": (PH, PKGS),
                         "desks.csv": (["Desk", "Allowed", "Head"], [["Rates", "L-IRS; L-FX", "Head"]])})
    d, rv, c = codes(f)
    assert c == set() and rv.score == 100.0 and rv.status == "GREEN" and rv.cost == 240.0 and not rv.switch_off


def test_leaver_and_disabled_account_are_switched_off_by_the_cutoff(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(), ent("cris", last="2026-10-30"), ent("dan", "L-FX")]),
                         "users.csv": (UH, [usr(), usr("cris", leave="2026-10-30"), usr("dan", enabled="False")]), "packages.csv": (PH, PKGS)})
    d, rv, c = codes(f)
    leavers = [x for x in rv.findings if x.code == "LEAVER"]
    assert len(leavers) == 2 and all(x.severity == "RED" and str(x.due) == "2026-11-25" for x in leavers)
    assert {r["user"] for r in rv.switch_off} == {"cris", "dan"} and rv.saving == 165.0 and rv.status == "RED"


def test_account_not_in_the_directory(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(), ent("svc-test", by="")]), "users.csv": (UH, [usr()]), "packages.csv": (PH, PKGS)})
    d, rv, c = codes(f)
    assert {"UNKNOWN-USER", "NO-APPROVAL"} <= c and "UNUSED" not in c
    assert next(r for r in rv.entitlements if r["user"] == "svc-test")["verdict"] == "remove"


def test_unused_and_never_used_with_grace_for_new_ones(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(last="2026-07-01"), ent("bea", granted="2026-06-01", last=""),
                                                   ent("cris", granted="2026-11-10", last=""), ent("dan")]),
                         "users.csv": (UH, [usr(), usr("bea"), usr("cris"), usr("dan")]), "packages.csv": (PH, PKGS)})
    d, rv, c = codes(f)
    assert {x.subject for x in rv.findings if x.code == "UNUSED"} == {"ana"}
    assert {x.subject for x in rv.findings if x.code == "NEVER-USED"} == {"bea"}          # cris is still in the grace period
    assert {r["user"] for r in rv.switch_off} == {"ana", "bea"}


def test_same_content_on_both_platforms(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(), ent(pkg="B-IRS", plat="Bloomberg B-PIPE", last="2026-09-30")]),
                         "users.csv": (UH, [usr()]), "packages.csv": (PH, PKGS)})
    d, rv, c = codes(f)
    dup = next(x for x in rv.findings if x.code == "DUPLICATE")
    assert dup.items == ["Bloomberg B-PIPE:ana:B-IRS"] and dup.saving == 130.0 and "UNUSED" not in c


def test_desk_policy_and_approval(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(), ent(pkg="L-FX", by="")]), "users.csv": (UH, [usr()]), "packages.csv": (PH, PKGS),
                         "desks.csv": (["Desk", "Allowed", "Head"], [["Rates", "L-IRS", "Marta"]])})
    d, rv, c = codes(f)
    pol = next(x for x in rv.findings if x.code == "OUT-OF-POLICY")
    assert pol.owner == "Marta" and pol.items == ["LSEG RTDS:ana:L-FX"] and "NO-APPROVAL" in c and rv.score == 50.0 and all(x.severity == "AMBER" for x in rv.findings)


def test_idle_package(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(pkg="L-FX", last="2026-06-01"), ent("bea", pkg="L-FX", last="2026-05-01")]),
                         "users.csv": (UH, [usr(), usr("bea")]), "packages.csv": (PH, PKGS)})
    d, rv, c = codes(f)
    idle = next(x for x in rv.findings if x.code == "PKG-IDLE")
    assert idle.subject == "LSEG RTDS/L-FX" and idle.saving == 90.0
    assert any(x["decision"].startswith("Cancel 1 package") for x in rv.decisions)


def test_invoice_over_billed_and_under_declared(tmp_path):
    inv = (["Platform", "Package", "BilledUnits", "DeclaredUnits"], [["LSEG RTDS", "L-IRS", "4", "4"], ["LSEG RTDS", "L-FX", "1", "1"]])
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(), ent("bea"), ent(pkg="L-FX"), ent("bea", pkg="L-FX")]),
                         "users.csv": (UH, [usr(), usr("bea")]), "packages.csv": (PH, PKGS), "invoice.csv": inv})
    d, rv, c = codes(f)
    over = next(x for x in rv.findings if x.code == "INV-OVER")
    under = next(x for x in rv.findings if x.code == "INV-UNDER")
    assert over.saving == 240.0 and over.severity == "AMBER" and under.subject == "LSEG RTDS/L-FX" and under.severity == "RED"


def test_non_display_applications(tmp_path):
    apps = (["App", "Name", "Platform", "Packages", "Owner", "LastUsed"],
            [["A1", "Pricer", "LSEG RTDS", "L-FX", "", RD], ["A2", "Curve", "LSEG RTDS", "L-IRS", "Ana", RD], ["A3", "Old feed", "LSEG RTDS", "L-IRS", "Ana", "2026-08-01"]])
    f = write(tmp_path, {"entitlements.csv": (EH, [ent()]), "users.csv": (UH, [usr()]), "packages.csv": (PH, PKGS), "applications.csv": apps})
    d, rv, c = codes(f)
    assert {(x.code, x.subject) for x in rv.findings} == {("APP-NONDISPLAY", "A1"), ("APP-NO-OWNER", "A1"), ("APP-IDLE", "A3")}


def test_package_with_no_fee(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (EH, [ent(), ent(pkg="L-NEW")]), "users.csv": (UH, [usr()]), "packages.csv": (PH, PKGS)})
    d, rv, c = codes(f)
    assert "PKG-UNKNOWN" in c and next(r for r in rv.entitlements if r["package"] == "L-NEW")["monthly_fee"] == 0.0


def test_other_column_names_and_semicolons(tmp_path):
    f = write(tmp_path, {"entitlements.csv": (["Source", "Login", "Subservice", "Granted", "Approver", "Last access"],
                                              [["Refinitiv TREP", "ana", "L-IRS", "2025-01-10", "Head", "20/11/2026"]]),
                         "users.csv": (["SamAccountName", "DisplayName", "Department", "Title", "Enabled", "LastLogonDate", "AccountExpires"],
                                       [["ana", "Ana", "Trading", "Rates", "True", RD, ""]])}, delimiter=";")
    d, rv, c = codes(f)
    assert d.entitlements[0].platform == "LSEG RTDS" and str(d.entitlements[0].last_used) == RD and c == set()


def test_missing_entitlements_file(tmp_path):
    (tmp_path / "users.csv").write_text("User\nana\n")
    try:
        load(tmp_path)
        assert False
    except FileNotFoundError as exc:
        assert "entitlements.csv" in str(exc)


def test_demo_end_to_end(tmp_path):
    data = simulate.write(tmp_path / "data")
    sm = run(data, tmp_path / "out")
    for name in OUTPUTS:
        assert (tmp_path / "out" / name).exists(), name
    assert sm["status"] == "RED" and sm["switch_off"] == 16 and sm["saving"] == 1500.0 and sm["leavers"] == 3 and sm["decisions"] == 6
    d = load(data)
    c = {f.code for f in review(d).findings}
    assert {"LEAVER", "UNKNOWN-USER", "UNUSED", "NEVER-USED", "DUPLICATE", "OUT-OF-POLICY", "NO-APPROVAL", "PKG-IDLE", "INV-OVER", "INV-UNDER",
            "APP-NONDISPLAY", "APP-NO-OWNER", "APP-IDLE"} <= c
    assert summary(d, review(d))["score"] == 78.4


def test_demo_is_deterministic(tmp_path):
    def digest(folder):
        return {p.name: hashlib.sha1(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}
    a = run(simulate.write(tmp_path / "a"), tmp_path / "oa")
    b = run(simulate.write(tmp_path / "b"), tmp_path / "ob")
    assert a == b and digest(tmp_path / "a") == digest(tmp_path / "b") and digest(tmp_path / "oa") == digest(tmp_path / "ob")
