# Market Data Entitlement Review

The question for the market data manager, a week before the vendors' cut-off: who can see which market data on LSEG RTDS and Bloomberg B-PIPE, who is still entitled after leaving, what nobody uses, whether the invoice and the declarations match what the entitlement systems say, and what to switch off before the next invoice. From the entitlements with their last use (DACS for LSEG, EMRS for Bloomberg), the directory, the packages with their contract fees, the applications that read data without a screen, the vendor invoice and what each desk may have, it puts together:

- **Who is entitled:** leavers and disabled accounts still entitled, accounts the directory does not know, entitlements with no recorded approval or outside the desk's policy.
- **Use:** entitlements unused for 90 days or never used, the same content paid on both platforms for one person, and packages nobody uses at all.
- **Invoice and declarations:** units billed above what is entitled (a credit to claim) and units declared below what is entitled (what an audit would find).
- **Non-display applications:** pricing engines, curve builders and feeds reading data without a non-display licence, with no owner or no longer reading.

Every finding has an owner and a due date (what saves money is due by the invoice cut-off), every entitlement gets a **verdict** (keep, review, remove), the removals become the **switch-off list** with their monthly saving, every desk gets a **clean score**, the choices (switch off, cancel a package, correct a declaration, licence or stop an application, claim a credit, desk heads to approve) become **decisions**, and `entitlement-pack.md` is the page for the desk heads.

Python 3.10+, standard library only. It runs with fictional demo data out of the box. A read-only PowerShell script looks up the entitled people in Active Directory.

It sits next to [37-iam-access-review](https://github.com/inigogonzalezgarcia/37-iam-access-review), which reviews who has access to applications, and [50-saas-licence-spend-review](https://github.com/inigogonzalezgarcia/50-saas-licence-spend-review), which does the same for SaaS licences.

![Report generated from the demo data](docs/report.webp)

## Why

Market data is one of the largest IT bills on a trading floor, it is charged per person and per package every month, and nobody is paid to remove anything:

- a trader left at the end of October and is still entitled to four packages;
- a test account nobody remembers has swap data on both platforms;
- a desk pays for commodity futures nobody has opened since July;
- one person has Eurozone government bonds on LSEG and on Bloomberg and only uses one;
- the invoice charges for two more credit index users than are entitled;
- six people can see European equities depth and four are declared;
- a bond pricing engine reads Bloomberg data with no non-display licence.

The review reads them together against the desk policies and the contract fees and turns them into a switch-off list, a short list of fixes and decisions. The policy is in `settings.json` and `desks.csv`; the rules are in `mde/checks.py`.

## What it checks

| Area | Code | Finding | Severity |
|---|---|---|---|
| Who is entitled | LEAVER, UNKNOWN-USER | Disabled account or past leave date still entitled; account not in the directory | RED |
| Who is entitled | NO-APPROVAL, OUT-OF-POLICY | No recorded approval; package not in the desk's policy | AMBER |
| Use | UNUSED, NEVER-USED | Not used in 90 days; never used after the 30-day grace period | AMBER |
| Use | DUPLICATE, PKG-IDLE | Same content and level on both platforms, one spare; a package nobody uses and no application reads | AMBER |
| Invoice and declarations | INV-OVER, PKG-UNKNOWN | Billed for more units than entitled; entitlements to a package with no fee | AMBER |
| Invoice and declarations | INV-UNDER | Fewer units declared than people entitled | RED |
| Non-display applications | APP-NONDISPLAY | A live application reads a package with no non-display licence | RED |
| Non-display applications | APP-NO-OWNER, APP-IDLE | No business owner; no data read in 30 days | AMBER |

Periods, the cut-off and the fees are the organisation's own policy and contracts in `settings.json` and `packages.csv`; the defaults are an example. [docs/data-format.md](docs/data-format.md) has every rule, column, setting and how the saving and the score are calculated.

## Outputs

| File | What |
|---|---|
| `report.html` | Score with its trend, tiles, decisions, the switch-off list, every finding by area, packages with their cost and real use, the invoice against entitlements and declarations, the applications and the desks |
| `entitlement-pack.md` | One page for the market data manager and the desk heads: result, headlines, decisions, red findings, switch-off list, desks and sources |
| `entitlements.csv` | Every entitlement with its last use, monthly fee, verdict and findings |
| `switch-off.csv` | What to remove before the cut-off, why, and what it saves each month |
| `packages.csv`, `invoice.csv` | Each package's cost, people entitled and really using it; each invoice line against entitlements and declarations |
| `desks.csv`, `applications.csv` | Cost, saving and clean score per desk; the non-display applications and their state |
| `findings.csv`, `actions.csv` | Every finding with severity, the entitlements it affects, monthly saving, owner and due date; the same as actions with a reference and a done column |

## Try it

```bash
git clone https://github.com/inigogonzalezgarcia/59-market-data-entitlement-review.git
cd 59-market-data-entitlement-review
python -m mde demo
```

Open `output/report.html` and `output/entitlement-pack.md`.

### The demo data

The demo is a made-up broker, Woodgrove Securities, with its trading floor in Madrid: 34 people on rates, government bonds, credit, equities sales, FX, risk and operations, 88 entitlements to 12 packages on LSEG RTDS and Bloomberg B-PIPE, and 4 applications that read data without a screen. The review runs on Friday 20 November 2026, five days before the cut-off for the December invoice.

Everything is fictional: names, packages, fees, figures and dates. The fees are not any vendor's prices. The problems are placed on purpose among entitlements that are fine:

- **Who is entitled:** a rates trader who left on 30 October with four packages, a salesperson whose account is disabled, a test account in both systems that is not in the directory, two entitlements outside the desk's policy and four with no approval.
- **Use:** five entitlements unused since the summer, a new one never opened, government bonds on both platforms for one trader, and a commodity futures package nobody has used since July.
- **Invoice and declarations:** two credit index users billed that do not exist, European equities depth declared for four people when six are entitled.
- **Applications:** the bond pricing engine reads Bloomberg data with no non-display licence, the credit spread monitor has no owner, a legacy risk feed stopped reading in August.

The result: **RED**; 78.4 % clean entitlements (7 points up on the last review); €8,000 a month in market data; 16 entitlements to switch off before the cut-off, saving €1,500 a month (€18,000 a year); 5 red and 16 amber findings and 6 decisions.

## Use it with your own data

1. Export the entitlements and their last use from DACS and EMRS into `entitlements.csv` (one row per person and package, [docs/data-format.md](docs/data-format.md)).
2. Look up the people in Active Directory (read-only):
   ```powershell
   .\scripts\Export-EntitledUsers.ps1 -EntitlementsPath .\data\entitlements.csv -DeskAttribute Title -OutputFolder .\data
   ```
   It reads each account with `Get-ADUser` (enabled, last logon, expiry date and the attribute that holds the desk) and changes nothing.
3. Add the rest:
   - `packages.csv` with the contract fee and whether a non-display licence is held;
   - `invoice.csv` from the vendor's invoice and the counts you declared;
   - `applications.csv`, `desks.csv`;
   - `data/settings.json`: the cut-off date, the periods and the owners.
4. Build the outputs:
   ```bash
   python -m mde review data/
   ```

[docs/entitlement-runbook.md](docs/entitlement-runbook.md) has the monthly cycle, how to read the result (who should not be there, what nobody uses, what the firm pays that nobody needs, whether the invoice matches, what reads data with no screen), how to switch off without surprises and what to keep as evidence for the vendor and exchange audits.

The exports contain names, accounts and contract fees. Keep them inside your organisation:

- real files at the top level (`entitlements*.csv`, `users*.csv`, `packages*.csv`, `applications*.csv`, `invoice*.csv`, `desks*.csv`, `settings.json`, `data/`) and the `output/` folder are excluded from Git by `.gitignore`;
- only the fictional files in `sample_data/` are committed.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs them on Python 3.10 and 3.12 on every push, checks that the committed sample data is what the simulator writes, and keeps the demo report and a screenshot as build artifacts.

15 tests: the parsers (amounts, platforms and dates); clean entitlements with no findings; leavers and disabled accounts with the cut-off as the due date; an account not in the directory; unused and never used with the grace period for new ones; the same content on both platforms; desk policy and approval; an idle package; the invoice over-billed and under-declared; non-display applications; a package with no fee; other column names and semicolons; a missing entitlements file; the demo end to end; and a deterministic demo.

## Next steps

- Run it every month a week before the vendors' cut-off and keep the score as `previous_score`.
- Add market data to the leaver checklist so the LEAVER finding disappears at the source.
- Read the entitlements and usage directly from the DACS and EMRS reports on a schedule.
- Add the exchange fees per package to show what each exchange costs by desk.

## Background

Built from my work supporting trading desks and their market data platforms:

- LSEG RTDS / TREP and Bloomberg B-PIPE / Server API, and FIX connectivity for electronic trading;
- Active Directory and PowerShell automation;
- software asset management and licence cost control, vendor management and contract negotiation;
- access reviews and audit responses under ISO 27001.

Written from scratch with fictional data; no employer data, systems or exports are used.

## Customisation and contact

Want this adapted to your environment? For example:

- your sources: DACS and EMRS reports, your inventory or market data management tool, your directory;
- your contracts: fee bases, enterprise licences, cut-off dates;
- your desks and their policies;
- the pack in the format your desk heads read.

Get in touch:

- Website (contact form): [inigogonzalezgarcia.github.io](https://inigogonzalezgarcia.github.io/about.html#contacto)
- LinkedIn: [linkedin.com/in/igonzalez93](https://www.linkedin.com/in/igonzalez93)

## License

MIT
