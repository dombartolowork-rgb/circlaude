---
name: circle-xero-mileage
description: Claim mileage in Xero for a work drive - find the trip in the diary and mail, screenshot the Google Maps route showing the miles, and fill in a Xero mileage claim with the map attached, coded to the job. The user checks it and clicks Submit themselves. Use when someone drove to a shoot, a client site, an event or a supplier and wants paying back. Triggers on "mileage", "claim mileage", "my drive to", "drove to", "miles", "petrol money", "travel claim", "mileage claim in Xero".
---

# Mileage claims in Xero

Circle pays mileage through **Xero Expenses** (not Pleo): a mileage claim, at the
rate on the person's past claims, with a **Google Maps screenshot showing the
miles** attached as the receipt. Finance approves it.

**Never connect or suggest the claude.ai Xero connector.** It is not approved at
Circle. Everything runs in **Orbit's own browser** (Chrome or Edge), which the user
signs in to themselves.

**Orbit fills the form. The user checks it and clicks Submit.** It is their claim
for their money, so they read it first. This is enforced in code: on xero.com,
`circle browser-click` refuses Save, Submit and similar.

First built 21 Dec 2026, for a CCEP428 shoot at Pemberton House, Uxbridge.

## 1. Pin down the trip

Get from the user, or find, four things: **the date, where from, where to, and
whether it was a return trip.**

- **The date and the destination.** If they say "my drive to X last week", check
  the calendar first. Shoots and site visits are often **not in the diary**, so
  if nothing is there, search mail for the place or the job (the Microsoft 365
  connector's `outlook_email_search`): RAMS, facilities, crew-list and call-sheet
  emails give the day and the address. Say where the date came from.
- **The job code.** From the same emails, or `circle tracker find`. Every claim is
  coded to a job.
- **Where they started.** Read `~/.circle/mileage.md` if it exists. Otherwise ask:
  home or the office? If home, ask for the postcode, and offer to save it in
  `~/.circle/mileage.md` so they are not asked again. **That file stays on their
  laptop. Never put anyone's home address in the repo, an email or a Teamwork
  note.**
- **Return or one way.** Most claims are home, site, home. Ask if the record does
  not make it obvious (they may have gone on to the office, or come back another
  day).

Circle's policy (confirmed by Dom, Dec 2026): **claim the full journey from home**
to a client site. The usual commute is not deducted.

## 2. Look at their past claims first

Open Xero and let them sign in:

```bash
circle browser-open https://login.xero.com/
```

Tell them straight away that the window is waiting. Once in, go to Purchases >
**Expenses** (`https://go.xero.com/app/!<org>/expenses/`). The list shows **their
own** claims: miles, description, date, account, amount and status.

From the past mileage claims, note:

- **The rate.** £0.45 a mile is HMRC's rate for the first 10,000 business miles
  in a tax year, and what Circle has paid. If their past claims show another rate,
  use theirs and say so.
- **The account.** Usually `369 - Direct- Mileage-Non Field Staff`. One older
  claim used `453 - Mileage- Non ...`; follow the most recent.
- **A claim to the same place.** It tells you the round-trip mileage they claimed
  before, which is a sense check for the new one.
- **That this trip is not already claimed.** Look for the same date.

To see a claim's full details (project, account), click its miles figure (e.g.
`88mi`) with `browser-click`, then **View all details**. A JavaScript `.click()`
on the row does nothing.

## 3. The Google Maps screenshot

Make **one** map with the whole journey on it, so finance sees one route and one
total. For a return trip, the start is also the last stop:

```
https://www.google.com/maps/dir/<start>/<destination>/<start>/data=!4m2!4m1!3e0?hl=en-GB
```

Each place with spaces as `+`, e.g. `Pemberton+House,+Bakers+Road,+Uxbridge+UB8+1EZ`.
`!3e0` is driving. Then:

```bash
circle browser-open "<that url>"
circle browser-shot "<scratchpad>/<JOB> mileage <d Mon yyyy>.png" --tab google.com/maps
```

**Open only one Maps page.** `--tab` matches on the address, and Google rewrites
it (postcodes become place names), so two Maps tabs are easy to confuse. Look at
the screenshot before going on: all stops in the panel, a route drawn, and the
**miles** visible on the selected route.

**Which route's miles to claim.** Maps picks the fastest route *now*, with today's
traffic, not the day they drove. In the panel it shows the alternatives with their
miles. Claim the route on the screenshot. If a shorter one is close, tell the user
both figures and let them choose. On 21 Dec 2026 the round trip was 91.6 miles
via M3 and M25, and M3 out with M4 back would have been 86.8. To show the picked
route's miles on the screenshot, click that route in the panel and re-shoot.

For one-way or multi-stop days (pick up kit, then site, then home), add each stop
in order in the URL.

## 4. Fill the claim

**New expense** (top right) > **Mileage claim**. The address becomes
`.../expenses/detail/create-new-mileage`; use `--tab create-new-mileage` from here.

Attach the screenshot first:

```bash
circle browser-upload "<the png>" --tab create-new-mileage
```

Then each field. Xero's fields are React, so **focus the field and type real
keystrokes**. Setting `.value` in JavaScript looks right and is thrown away. To
focus without clicking, `browser-eval "document.querySelector('<sel>').focus()"`
is fine (focus is not a click).

| Field | Selector | Value |
|---|---|---|
| Mileage to claim (mi) | `#mileage-to-claim-input` | the miles from the map, e.g. `91.6` |
| Rate (GBP per mi) | `#mileage-rate-input` | from their past claims, usually `0.45` |
| Description | `#expense-description-field-input` | `<JOB CODE> - <what it was> at <place> (home and back)` |
| Travelled on | the date input | **click the day in the picker**, see below |
| Account | placeholder `Search accounts` | type `369`, then click the `[role=option]` starting `369 - Direct-` |
| Location, Cost Centre | | leave blank unless their past claims set them |
| Assign to project or customer | placeholder `Search projects or customers` | the job, see below |
| Label | | leave blank |

**The date ignores typing.** Click the date field (its text is today's date, e.g.
`21 Dec 2026`), then click the day button:

```bash
circle browser-click "17" --css 'button[aria-label="Thursday, 17 December 2026"]' --tab create-new-mileage
```

For a different month, use the picker's month arrows first. Read the value back.

**Assigning the job.** Type the job code (e.g. `SUB135`) and click the
`[role=option]` showing it. **New jobs are often not in Xero's project list yet**
(CCEP428 was missing in Dec 2026 while 427 and 429 were there). Try the code, then
a few words of the job name. If it is not there:

1. Clear the field, type the client name, and pick the option that is **the
   client alone** (no job name after it). It is usually last in the list. Mark it
   and click it:
   ```bash
   circle browser-eval "(()=>{const o=[...document.querySelectorAll('[role=option]')].filter(e=>e.offsetParent&&e.innerText.trim().replace(/\s+/g,' ')=='CCE Coca Cola Europacific Partners');o[0].scrollIntoView();o[0].setAttribute('data-pick','1');return o.length})()" --tab create-new-mileage
   circle browser-click "Coca Cola" --css '[data-pick="1"]' --tab create-new-mileage
   ```
2. Keep the job code at the start of the description, so finance can recode it.
3. Tell the user, and offer **Save draft** instead of Submit if they would rather
   wait for finance to add the project.

## 5. Hand it over

Read the whole form back (`browser-eval` over the visible inputs, and the
**Total** at the bottom), take a `browser-shot` and look at it, then show the user
a table: receipt, miles, rate, **total**, description, date, account, assigned to,
and where each came from. Then:

> It's filled in and waiting in the Xero window. Check it, then click **Submit**
> (or **Save draft** to finish it later).

Stop there. Do not click it for them, even if they say "go ahead".

## 6. Confirm and clean up

When they say it is done, reload the Expenses list. A submitted claim shows under
**Awaiting approval** with status **Submitted**, and the Submitted total at the
top goes up. Say the figure.

```bash
circle browser-close
```

On a shared or borrowed laptop, `circle browser-close --wipe`.

## Gotchas

- **Typing into a field that already has text appends.** Use `browser-type --clear`.
- **The guard also refuses Enter on xero.com**, since it can submit. Use Tab.
- **A claim is in the user's own name only.** Orbit cannot claim for someone else,
  and should not try.
- **Several trips** (a week of shoots): one claim per day, each with its own map.
  Fill one, hand it over, and open a fresh form for the next.
