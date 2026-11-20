# Running the market data entitlement review

## The cycle

| When | What | Who |
|---|---|---|
| Every month, a week before the vendors' cut-off | Export the entitlements and last use from DACS and EMRS into entitlements.csv; `Export-EntitledUsers.ps1` for the directory; the package list with the contract fees; last month's invoice; the applications | Market data manager, market data platform team |
| Same day | `python -m mde review data/`; send entitlement-pack.md to the desk heads | Market data manager |
| Before the cut-off | Switch off what is on switch-off.csv; cancel idle packages with the vendor | Market data platform team, vendor management |
| Within two weeks | Reds: declarations below the entitlements, applications reading data without a non-display licence | Compliance |
| After | Credits for over-billing; desk heads approve or remove what is outside policy; this score kept as `previous_score` | Vendor management, desk heads |

## Reading the result

1. **Who should not be there at all?** Leavers and accounts the directory does not know. They cost money and are what an audit
   finds first. Add market data to the leaver checklist so they stop appearing.
2. **What is nobody using?** Unused, never used, the same content paid on both platforms. Ask the person before the cut-off:
   a trader who uses a page once a quarter may still need it.
3. **What is the firm paying for that nobody needs?** Idle packages are a vendor conversation, not a user one.
4. **Does the invoice match?** Billed above entitled is a credit to claim; declared below entitled is a risk: clean up first,
   then declare what is left.
5. **What reads data with no screen?** Pricing engines, curve builders and risk feeds need their own licence and an owner.

## Switching off without surprises

- Tell the person and their desk head the day before; keep the list of what was removed in case it has to come back.
- Remove in the entitlement system (DACS, EMRS), not only in the application.
- A package used by an application stays until the application owner confirms.

## Evidence

findings.csv and actions.csv with their dates, switch-off.csv with what was removed, entitlements.csv and invoice.csv are the
record of the month; keep them with the invoice for the vendor and exchange audits.
