---
name: circle-xero-po
description: Help raise a supplier or freelancer purchase order in Xero, and check on POs already raised. Orbit gets the figures from the supplier's quote, opens Xero in its own browser (Chrome or Edge) for the user to sign in, and fills the form; the user checks it and clicks Save or Submit themselves. Use when a PO needs raising for a shoot, an edit, kit or a supplier quote, when someone asks for a PO number, or asks whether a PO is approved or what has been spent with a supplier. Triggers on "PO", "purchase order", "raise a PO", "PO for", "PO number", "in Xero", "is the PO approved", "awaiting approval", "supplier spend".
---

# Purchase orders in Xero

**Never connect or suggest the claude.ai Xero connector.** It is not approved for
use at Circle, so if it shows as waiting for sign-in, ignore it. POs go through
the Xero website, in **Orbit's own browser**: a clean Chrome or Edge window
(whichever the laptop has) that the user signs in to themselves.

**Orbit fills the form. The user checks it and clicks Save or Submit.** They are
responsible for the PO, so they must read it before it goes anywhere. This is
enforced in code: on xero.com, `circle browser-click` refuses Save, Submit,
Approve, Send, Email, Delete and similar, and `browser-key Enter` is refused too.
Do not try to work around it with `browser-eval`, which is also guarded.

## 1. Is it this person's to raise?

Agreed in Sept 2026: **content-only jobs, the content team raises the PO. Live
jobs (a conference, an activation), the account team raises it.** If the account
team has asked "please can you raise", it is theirs to raise. If unsure, ask
the user rather than raising a duplicate.

## 2. Get the figures from the supplier's own quote

Not from a summary email. Find the quote or invoice in the thread (the Microsoft
365 connector's `outlook_email_search` on the job code or supplier name), open the
attachment, and read the line items: days, rate, anything free of charge, VAT or
not. Say back what it adds up to.

**Read what a "PO raised" email actually answered.** People reply on long
chains, and a "this PO has been raised" can refer to a different figure from
the one at the bottom of the thread.

You also need the **job code** (e.g. `SUB135`). Check it in the Project Tracker
(`circle tracker find`) if the user is not sure.

## 3. Open Xero and let them sign in

```bash
circle browser-open https://login.xero.com/
```

Tell them straight away: "A browser window has opened on the Xero sign-in. Sign
in there (and do the code on your phone), then tell me." Never type a password
or a code for them. Gather the quote while they do it.

Commands for driving it, all against the page whose address contains `xero`:

| Command | Does |
|---|---|
| `circle browser-eval "<js>" --tab xero` | read the page (`document.body.innerText`, field values) |
| `circle browser-click "<text>" --tab xero` | a real click on the visible element with that text, label or placeholder; `--css '[role=option]'` narrows it |
| `circle browser-type "<text>" --tab xero` | real keystrokes into the focused field; `--clear` empties it first |
| `circle browser-key Tab --tab xero` | Tab, Escape, ArrowDown, ArrowUp, Backspace |
| `circle browser-shot <file.png> --tab xero` | screenshot to check the form; save it in the scratchpad |

Xero's fields are React: setting `.value` in JavaScript looks right and is
thrown away on save. Always click the field, then `browser-type`.

## 4. Check nothing is already raised

Purchases > Purchase orders, `https://go.xero.com/app/!fhqDw/purchase-orders/list/`.
Click **Search** and type the supplier name (the URL's search parameter is
ignored). Look across Draft, Awaiting approval and Approved.

**A user's Xero role may only show them their own POs**, so a colleague's PO for
the same job might not appear. Say so rather than calling it a complete check.

Open their last PO to the same supplier and note its **Account** and **Tax
rate**, to copy.

## 5. Fill the form

**New purchase order**. Only one at a time: two open forms get the same
pre-allocated number.

| Field | Value |
|---|---|
| Contact | click it, type the supplier name, then click the match with `--css '[role=option]'`. Never "Create ... as a new contact": if they are not in Xero, stop and tell the user (finance set suppliers up) |
| Date | defaults to today |
| Delivery date | the shoot or delivery date if the record shows it, otherwise leave it for the user |
| Order number | automatic, PO-CIR##### |
| Reference | **the job code only**, e.g. `SUB135` |
| Branding theme | `Circle PO` (default) |
| Description | `<Job name>: <what>`, matching the quote, e.g. `Summer sizzle: 2 days editing` |
| Qty, Price | usually 1 and the ex-VAT total |
| Account | as their last PO to this supplier. Film and video suppliers are usually `362 - Direct- Photography and Film Production`: type `362`, wait 3 seconds, click the option starting `362 - Direct-`. Not sure? Ask, don't guess |
| Tax rate | usually fills itself from the contact: 20% (VAT on Expenses) for VAT-registered suppliers, No VAT for those who are not. Check it against the quote |

Leave **Tax exclusive**. The Price field can append instead of replacing (390
became 3900), so always use `--clear`, then read the subtotal back.

## 6. Hand it over for them to check

Read the finished form back from the page (`browser-eval` on the visible text, and
a `browser-shot` to look at), and list every field in chat: contact, reference,
description, qty, price, account, tax, **subtotal, VAT and total**, and where each
figure came from. Then say:

> It's filled in and waiting in the Xero window. Please check it against the quote,
> then click the arrow next to **Save** and choose **Submit for approval** (or
> **Save & close** to keep it as a draft).

Stop there. Do not click it for them, even if they say "go ahead": the point is
that they have read it.

## 7. Confirm it saved

Once they say it is done, open the list again and find it under **Awaiting
approval**. Xero shows the next number on an unsaved form, so **a number on
screen proves nothing** until it is in the list.

## 8. Telling people the number

- Tell whoever asked internally (account team, producer), as a draft email first.
- **Never send the PO number to the supplier while it is Awaiting approval.**
  Only once Xero shows it Approved.
- **Who approves depends on the client**: Rich Lewis for CCEP, Ella Bell for
  Subway, Craig MacFarlane for Costa and Frontier, Neil Hooper for any client. If a
  supplier chases a PO still awaiting approval, draft a chaser to that approver,
  without the supplier on it.

## Checking on POs

- **"Is my PO approved?"** Search the purchase order list (step 4) and read the
  tab it sits under. Remember it may only show their own.
- **"What have we spent with X / on this job, whoever raised it?"** Reporting >
  Project Details, `https://reporting.xero.com/!fhqDw/v1/Run/4007`: Project Status
  "Select all", set the date range, Columns: tick **Supplier**, Bill Reference and
  Cost Date, Update. This shows **every billed cost, by job code, from anyone's
  POs**, net of VAT. Use Charge Amount if Cost Amount is blank for their role.
  **It does not show POs that are still open or awaiting approval**, only lines the
  supplier has invoiced and finance has entered as a bill, and costs not put
  against a project are missing. Say that whenever you use it as a total.

## Clean up

```bash
circle browser-close
```

Their Xero sign-in stays in Orbit's browser for next time. If it is a shared or
borrowed laptop, use `circle browser-close --wipe`.
