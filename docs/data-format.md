# Data format

Every file is CSV (comma or semicolon, UTF-8 or UTF-16), column names are matched without case, spaces or accents. Only
`entitlements.csv` is required; each other file turns on its checks.

## entitlements.csv (required): who is entitled to what, and when they last used it

One row per person and package. Join the two platforms into one file:

- **LSEG RTDS / TREP:** the users and the products they are permissioned for in DACS, with the last access from the DACS usage
  records if your installation keeps them.
- **Bloomberg B-PIPE:** the users and their EIDs from EMRS, with the last use from its usage reports.

| Column | Also read as | Notes |
|---|---|---|
| Platform | Source, System | LSEG, Refinitiv, RTDS, TREP or DACS → `LSEG RTDS`; Bloomberg, B-PIPE or EMRS → `Bloomberg B-PIPE` |
| User | Login, SamAccountName, UUID | The same id as the directory (map a Bloomberg UUID to the login before) |
| Package | Product, Subservice, EID | The same name as in packages.csv |
| GrantedOn | Granted, Created | Date the entitlement was given; a new one may stay unused for `grace_days` |
| ApprovedBy | Approver | Empty: no recorded approval |
| LastUsed | Last access | Empty: never used |

## users.csv: the directory (`scripts/Export-EntitledUsers.ps1`)

| Column | Also read as | Notes |
|---|---|---|
| User | SamAccountName, Login | |
| Name, Department | DisplayName | |
| Desk | Team, Title | Matched to desks.csv |
| Enabled | Active | False: the account is disabled |
| LastLogon | LastLogonDate | Shown in the outputs |
| LeaveDate | AccountExpires, LastDay | On or before the review date: a leaver |

Without users.csv the review cannot see leavers or unknown accounts.

## packages.csv: what each package is and what it costs

| Column | Also read as | Notes |
|---|---|---|
| Platform, Package | Product, Subservice, EID | |
| Content, Level | Description, Depth | Two packages with the same content and level on both platforms are a duplicate for the same person |
| FeeBasis | Basis | user (default), device or enterprise; enterprise fees are not counted per person |
| MonthlyFee | Fee | This organisation's contract figure per unit and month |
| NonDisplayLicence | Non-display licence | yes: applications may read it without a screen |

## applications.csv: what reads data without a screen

App, Name, Platform, Packages (separated by `;`), Owner, LastUsed.

## invoice.csv: the vendor's invoice for the month

Platform, Package, BilledUnits, DeclaredUnits (the count the organisation reported; when empty the billed count is used).

## desks.csv: what each desk may have

Desk, Allowed (packages separated by `;`), Head (the person who approves). People on a desk with no row are not checked
against a policy.

## settings.json

| Setting | Default | Meaning |
|---|---|---|
| organisation, review_date | | |
| invoice_cutoff | review date + 14 days | The date a cancellation must reach the vendor to leave the next invoice; savings are due then |
| currency | EUR | EUR, GBP, USD or CHF for the outputs |
| unused_days | 90 | Not used for this long: unused |
| grace_days | 30 | A new entitlement may stay unused this long |
| app_unused_days | 30 | An application that has not read data for this long is idle |
| score_amber, score_red, previous_score | 90, 75, none | Status and trend |
| owners | mdm, platform, compliance, procurement | Who owns each kind of finding |

## Checks

| Code | When | Severity |
|---|---|---|
| LEAVER | The account is disabled or the leave date has passed, and the person is still entitled | RED |
| UNKNOWN-USER | The entitled account is not in the directory | RED |
| NO-APPROVAL | No recorded approval | AMBER |
| OUT-OF-POLICY | The package is not in the desk's policy | AMBER |
| UNUSED | Last used more than `unused_days` ago | AMBER |
| NEVER-USED | Never used, granted more than `grace_days` ago | AMBER |
| DUPLICATE | Same content and level on both platforms for one person; the one used less (unused, or 30+ days behind) is spare | AMBER |
| PKG-IDLE | Nobody used the package in `unused_days` and no live application reads it | AMBER |
| PKG-UNKNOWN | Entitlements to a package with no row in packages.csv | AMBER |
| INV-OVER | Billed for more units than are entitled | AMBER |
| INV-UNDER | Fewer units declared than people entitled | RED |
| APP-NONDISPLAY | A live application reads a package with no non-display licence | RED |
| APP-NO-OWNER, APP-IDLE | Application with no business owner; no data read in `app_unused_days` | AMBER |

## How it is worked out

1. **Switch-off list:** every entitlement of a leaver or unknown account, unused, never used or a spare duplicate, and every
   entitlement to an idle package; each with its monthly fee and the invoice cut-off as the date.
2. **Saving:** the sum of their monthly fees (per user or device packages).
3. **Cost:** per package, the fee times the people entitled (or the enterprise fee).
4. **Clean score:** the share of entitlements with no finding, per organisation and per desk. Status: RED with any red finding
   or a score below `score_red`, AMBER with any amber finding or below `score_amber`.

Fees, periods and the cut-off are the organisation's own contract and policy; the defaults are an example.
